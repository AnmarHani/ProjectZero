# SPDX-License-Identifier: AGPL-3.0-only

"""An org admin opens one item with a reason. It opens nothing else, and only until it expires."""

import json
from datetime import timedelta
from io import BytesIO

import pytest
from django.test import Client, RequestFactory
from django.utils import timezone
from freezegun import freeze_time

from projectzero.core import jobs, notify
from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import not_found_response
from projectzero.core.job_models import Job
from projectzero.items import second_names, values
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.items.meeting_models import Meeting
from projectzero.org import audience, roles
from projectzero.org.models import Grant, ItemAccess
from projectzero.req import queues
from projectzero.tests.desk import caller, desk, refusal, send  # noqa: F401
from projectzero.tests.give import ORG, give, lend, take
from plane.db.models import (
    FileAsset,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueComment,
    IssueLabel,
    IssueLink,
    IssueRelation,
    IssueType,
    Label,
    Notification,
    Project,
    State,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

REASON = "Mona is ill and the client waits for the contract"
WEB_1 = "items/WEB-1/"
OPEN = f"{WEB_1}emergency-access/"


@pytest.fixture
def project(workspace):
    def make(code):
        made = Project.objects.create(name=f"Project {code}", identifier=code, workspace=workspace, network=0)
        State.objects.create(name="Todo", project=made, group="unstarted", default=True, color="#000")
        return made

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def item(web):
    """WEB-1"""
    return Issue.objects.create(name="Contract", description_html="<p>The draft</p>", priority="high", project=web)


@pytest.fixture
def mona(make_user, web):
    """Manages the project."""
    user = make_user("mona@example.com", display_name="Mona")
    give(user, "manager", {"project": web.id})
    return user


@pytest.fixture
def huda(make_user, item, mona):
    """An org admin with a role in no project."""
    user = make_user("huda@example.com", first_name="Huda", display_name="Huda")
    give(user, "admin", ORG)
    return user


def answer(response):
    return response.status_code, response.content


def not_found():
    return answer(not_found_response(RequestFactory().get("/")))


def entries(action):
    return AuditEntry.objects.filter(action=f"emergency_access.{action}")


@pytest.mark.feature("audit")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "  \n"}])
def test_it_needs_a_reason(huda, body):
    ask = caller(huda)
    assert refusal(ask("POST", OPEN, body)) == (422, "reason_required")
    # Also where there is no such item, so nobody finds out which numbers exist without leaving a trace.
    assert refusal(ask("POST", "items/WEB-99/emergency-access/", body)) == (422, "reason_required")
    assert not ItemAccess.objects.exists() and not entries("granted").exists()


def test_it_is_recorded_and_the_managers_are_told(huda, make_user, web, item):
    lina = make_user("lina@example.com", language="ar")
    give(lina, "manager", {"project": web.id})
    give(make_user("omar@example.com"), "editor", {"project": web.id})
    before = timezone.now()
    response = caller(huda)("POST", OPEN, {"reason": f" {REASON} "})
    assert response.status_code == 201

    row = ItemAccess.objects.get()
    assert (row.issue, row.user, row.granted_by, row.reason) == (item, huda, huda, REASON)
    assert before <= row.expires_at - timedelta(hours=24) <= timezone.now()
    assert response.json() == {
        "expires_at": row.expires_at.isoformat().replace("+00:00", "Z"),
        "kind": "work_item",
    }

    entry = entries("granted").get()
    assert (entry.actor_id, entry.reason, entry.project_id) == (huda.id, REASON, web.id)
    assert (entry.target_type, entry.target_id, entry.target_ref) == ("work_item", str(item.id), "WEB-1")
    assert entry.after.keys() == {"expires_at"} and entry.before is None

    told = {row.receiver.email: row.data["pz"] for row in Notification.objects.all()}
    assert told.keys() == {"mona@example.com", "lina@example.com"}
    notice = told["mona@example.com"]
    assert (notice["kind"], notice["open"]) == ("emergency_access.granted", {"type": "work_item"})
    assert notice["title"] == "Huda opened WEB-1 with emergency access"
    until = row.expires_at.strftime("%Y-%m-%d %H:%M")
    assert notice["text"] == f"Huda can read WEB-1 until {until}, and cannot change it. The reason given: {REASON}"
    assert told["lina@example.com"]["title"] == "وصول طارئ إلى WEB-1 باسم Huda"
    assert Job.objects.filter(kind="core.email").count() == 2


def test_only_who_may_use_it(huda, mona, make_user):
    for person in (mona, make_user("omar@example.com")):
        assert refusal(caller(person)("POST", OPEN, {"reason": REASON})) == (403, "forbidden")
    assert not ItemAccess.objects.exists()
    give(mona, ["org.emergency.use"], ORG)
    assert refusal(caller(mona)("POST", OPEN, {"reason": REASON})) == (409, "already_open")


def test_pressing_twice_tells_the_managers_once(huda):
    ask = caller(huda)
    assert ask("POST", OPEN, {"reason": REASON}).status_code == 201
    assert refusal(ask("POST", OPEN, {"reason": REASON})) == (409, "already_open")
    assert ItemAccess.objects.count() == entries("granted").count() == Notification.objects.count() == 1


@pytest.mark.parametrize(
    "number", ["WEB-2", "NO-1", "WEB", "1", "WEB-1-1", "WEB-x", "WEB-99999999999", "W%00B-1", "%27-1"]
)
def test_an_unknown_number_is_not_found(huda, number):
    for method, path, body in (("GET", "", None), ("POST", "emergency-access/", {"reason": REASON})):
        assert answer(caller(huda)(method, f"items/{number}/{path}", body)) == not_found()


def test_a_request_is_shown_on_its_own_page_only(desk, make_user):  # noqa: F811
    """Not here, neither with emergency access nor for those who may open the request."""
    huda = make_user("huda@example.com")
    give(huda, "admin", ORG)
    request = send(desk.sara, desk.laptop)
    path = f"items/{queues.number(request.issue)}/"
    lend(huda, request.issue.id)
    for person in (huda, desk.sara, desk.mona):
        assert caller(person)("GET", f"requests/{queues.number(request.issue)}/").status_code == 200
        assert answer(caller(person)("GET", path)) == not_found()
    # Its own page recorded that Huda read it.
    assert entries("item_opened").count() == 1


@pytest.fixture
def contents(web, item, mona):
    """Everything that belongs to the item."""
    inside = {"project": web, "issue": item}
    label = Label.objects.create(name="Legal", color="#f00", project=web, workspace=web.workspace)
    IssueLabel.objects.create(label=label, **inside)
    IssueAssignee.objects.create(assignee=mona, **inside)
    IssueLink.objects.create(title="Terms", url="https://example.com/terms", **inside)
    IssueComment.objects.create(actor=mona, comment_html="<p>Signed?</p>", **inside)
    IssueActivity.objects.create(
        actor=mona, verb="updated", field="name", old_value="Draft", new_value="Contract", epoch=1, **inside
    )
    Issue.objects.filter(id=item.id).update(
        type=IssueType.objects.create(name="Paper", workspace=web.workspace, logo_props={"in_use": "icon"})
    )
    for name, is_uploaded in (("contract.pdf", True), ("never sent.pdf", False)):
        FileAsset.objects.create(
            workspace=web.workspace,
            entity_type="ISSUE_ATTACHMENT",
            attributes={"name": name, "type": "application/pdf", "size": 1200},
            asset=f"{web.workspace_id}/{name}",
            is_uploaded=is_uploaded,
            **inside,
        )


def test_what_is_shown(huda, mona, item, contents):
    second_names.put(Label.objects.get(name="Legal"), "الشؤون القانونية")
    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    response = ask("GET", "items/web-1/")
    assert response.status_code == 200
    shown = response.json()

    assert {name: shown[name] for name in ("id", "name", "description_html", "priority", "sequence_id")} == {
        "id": str(item.id),
        "name": "Contract",
        "description_html": "<p>The draft</p>",
        "priority": "high",
        "sequence_id": 1,
    }
    assert (shown["state"]["name"], shown["state"]["id"]) == ("Todo", shown["state_id"])
    assert shown["state"]["name_ar"] == ""
    assert [(each["name"], each["name_ar"]) for each in shown["labels"]] == [("Legal", "الشؤون القانونية")]
    assert [each["display_name"] for each in shown["assignees"]] == ["Mona"]
    assert shown["assignee_ids"] == [str(mona.id)]
    assert (shown["type"]["name"], shown["type"]["id"]) == ("Paper", shown["type_id"])
    assert [each["url"] for each in shown["issue_link"]] == ["https://example.com/terms"]
    [comment], [change] = shown["comments"], shown["activity"]
    assert (comment["comment_html"], comment["actor_detail"]["display_name"]) == ("<p>Signed?</p>", "Mona")
    assert (change["field"], change["old_value"], change["new_value"]) == ("name", "Draft", "Contract")
    [file] = shown["issue_attachments"]
    assert (
        file["attributes"]["name"] == "contract.pdf"
        and file["asset_url"] == f"/api/pz/{WEB_1.lower()}?attachment={file['id']}"
    )
    until = ItemAccess.objects.get().expires_at.isoformat().replace("+00:00", "Z")
    access = {"reason": REASON, "expires_at": until}
    assert shown["pz"] == {
        "number": "WEB-1",
        "read_only": True,
        "access": access,
        "fields": [],
        "values": {},
        "meeting": None,
    }
    assert "Project WEB" not in response.content.decode(), "the project itself stays closed"


def test_who_is_in_the_project_gets_it_without_a_record(huda, mona):
    shown = caller(mona)("GET", WEB_1).json()
    assert (shown["name"], shown["pz"]["access"]) == ("Contract", None)
    assert not entries("item_opened").exists()


def test_each_opening_is_recorded(huda, item, web):
    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    ask("GET", WEB_1)
    ask("GET", WEB_1)
    assert entries("item_opened").count() == 2
    for entry in entries("item_opened"):
        assert (entry.actor_id, entry.target_id, entry.target_ref, entry.project_id) == (
            huda.id,
            str(item.id),
            "WEB-1",
            web.id,
        )


@pytest.fixture
def storage(monkeypatch):
    data = {}
    monkeypatch.setattr(FileAsset._meta.get_field("asset").storage, "open", lambda path, mode: BytesIO(data[path]))
    return data


def test_it_ends_at_the_minute_it_expires_and_the_files_with_it(huda, contents, storage, mona):
    start = timezone.now()
    ask = caller(huda)
    storage[FileAsset.objects.get(is_uploaded=True).asset.name] = b"%PDF-1.4"
    with freeze_time(start):
        ask("POST", OPEN, {"reason": REASON})
        [file] = ask("GET", WEB_1).json()["issue_attachments"]
        path = file["asset_url"].removeprefix("/api/pz/")
        assert answer(caller(mona)("GET", path)) == not_found()
    with freeze_time(start + timedelta(hours=23, minutes=59)):
        response = ask("GET", path)
        assert response["Content-Type"] == "application/pdf"
        assert response["Content-Disposition"].startswith("attachment")
        assert b"".join(response.streaming_content) == b"%PDF-1.4"
        assert entries("item_opened").count() == 1
    for later in (timedelta(hours=24), timedelta(days=3)):
        with freeze_time(start + later):
            assert answer(ask("GET", WEB_1)) == not_found()
            assert answer(ask("GET", path)) == not_found()
    with freeze_time(start + timedelta(days=3)):
        assert ask("POST", OPEN, {"reason": REASON}).status_code == 201, "they may ask again"


def test_the_number_of_hours_is_a_setting(huda, settings):
    settings.PZ_EMERGENCY_HOURS = 2
    caller(huda)("POST", OPEN, {"reason": REASON})
    left = ItemAccess.objects.get().expires_at - timezone.now()
    assert timedelta(minutes=119) < left <= timedelta(hours=2)


def test_a_deactivated_person_reads_nothing(huda):
    caller(huda)("POST", OPEN, {"reason": REASON})
    ask = caller(huda)
    huda.is_active = False
    huda.save()
    assert ask("GET", WEB_1).status_code == 401


def test_it_ends_when_the_person_is_no_org_admin_any_more(huda, contents):
    caller(huda)("POST", OPEN, {"reason": REASON})
    assert caller(huda)("GET", WEB_1).status_code == 200
    take(Grant.objects.get(role__key="admin"))
    assert answer(caller(huda)("GET", WEB_1)) == not_found()


@pytest.mark.feature("access")
def test_plane_stays_closed(huda, web, item, contents):
    caller(huda)("POST", OPEN, {"reason": REASON})
    assert caller(huda)("GET", WEB_1).status_code == 200
    plane = Client()
    plane.force_login(huda)
    here = f"/api/workspaces/northwind/projects/{web.id}/"
    files = f"/api/assets/v2/workspaces/northwind/projects/{web.id}/"
    file, comment = FileAsset.objects.get(is_uploaded=True), IssueComment.objects.get()
    for method, url, body in (
        ("GET", here, None),
        ("GET", f"{here}issues/", None),
        ("GET", f"{here}issues/{item.id}/", None),
        ("PATCH", f"{here}issues/{item.id}/", {"name": "Mine"}),
        ("GET", f"{here}issues/{item.id}/history/", None),
        ("POST", f"{here}issues/{item.id}/comments/", {"comment_html": "<p>x</p>"}),
        ("PATCH", f"{here}issues/{item.id}/comments/{comment.id}/", {"comment_html": "<p>x</p>"}),
        ("GET", f"{files}issues/{item.id}/attachments/", None),
        ("GET", f"{files}issues/{item.id}/attachments/{file.id}/", None),
        ("GET", f"{files}{file.id}/", None),
        ("GET", "/api/workspaces/northwind/work-items/WEB-1/", None),
    ):
        response = plane.generic(method, url, json.dumps(body), "application/json")
        assert answer(response) == not_found(), f"{method} {url}"


@pytest.mark.feature("access")
def test_no_other_item_opens_or_is_named(huda, mona, web, item, project):
    """Not one of the same project, nor one that the item is connected with."""
    other = project("SEC")
    names = ("Salary list", "Parent of it", "Part of it", "Elsewhere")
    sibling, parent, part, elsewhere = (
        Issue.objects.create(name=name, project=other if name == "Elsewhere" else web) for name in names
    )
    Issue.objects.filter(id=item.id).update(parent=parent)
    Issue.objects.filter(id=part.id).update(parent=item)
    inside = {"project": web, "issue": item}
    IssueRelation.objects.create(related_issue=sibling, relation_type="blocked_by", **inside)
    IssueRelation.objects.create(issue=elsewhere, related_issue=item, relation_type="relates_to", project=other)
    for field, named in (("blocked_by", sibling), ("parent", parent), ("relates_to", elsewhere)):
        number = f"{named.project.identifier}-{named.sequence_id}"
        IssueActivity.objects.create(field=field, new_value=number, new_identifier=named.id, old_value="", **inside)

    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    response = ask("GET", WEB_1)
    shown, text = response.json(), response.content.decode()
    for hidden in (sibling, parent, part, elsewhere):
        number = f"{hidden.project.identifier}-{hidden.sequence_id}"
        for trace in (hidden.name, str(hidden.id), f'"{number}"'):
            assert trace not in text
        assert answer(ask("GET", f"items/{number}/")) == not_found()
    assert (shown["parent_id"], shown["sub_issues_count"]) == (None, 0)
    assert shown["issue_relation"] == shown["issue_related"] == []
    assert {each["new_value"] for each in shown["activity"]} == {"a private item"}

    seen = caller(mona)("GET", WEB_1).json()
    assert (seen["parent_id"], seen["sub_issues_count"]) == (str(parent.id), 1)
    assert [each["name"] for each in seen["issue_relation"]] == ["Salary list"]
    assert seen["issue_related"] == [], "of a project that she is not in"


def run_at_expiry():
    Job.objects.filter(kind="emergency_access.expire").update(run_at=timezone.now())
    with freeze_time(ItemAccess.objects.latest("expires_at").expires_at):
        for job in Job.objects.filter(kind="emergency_access.expire"):
            jobs.run_job(job.id)
            job.refresh_from_db()
            assert job.state == Job.State.DONE, job.last_error


@pytest.mark.parametrize("has_a_role", [False, True])
def test_what_they_were_told_about_the_item_goes_with_the_access(huda, web, item, has_a_role):
    caller(huda)("POST", OPEN, {"reason": REASON})
    assert Job.objects.get(kind="emergency_access.expire").run_at == ItemAccess.objects.get().expires_at
    notify.send(
        "emergency_access.granted",
        [huda.id],
        item_id=item.id,
        title_key="emergency.granted_title",
        text_key="emergency.granted_text",
        params={"name": "x", "number": "WEB-1", "until": "", "reason": ""},
    )
    if has_a_role:
        role = give(huda, "editor", {"project": web.id})
    run_at_expiry()
    assert Notification.objects.filter(receiver=huda).exists() == has_a_role
    assert Notification.objects.exclude(receiver=huda).count() == 1, "the managers keep theirs"
    if has_a_role:
        take(role)


@pytest.mark.feature("audit")
def test_the_log_shows_it_in_full_to_who_may_open_the_item_only(huda, mona, make_user):
    caller(huda)("POST", OPEN, {"reason": REASON})
    caller(huda)("GET", WEB_1)
    give(mona, ["org.audit.read"], ORG)
    another = make_user("lina@example.com")
    give(another, "admin", ORG)

    def log(person):
        return caller(person)("GET", "audit/?target=WEB-1").json()["results"]

    read, granted = log(mona)
    assert read["sentence"] == "Huda read the work item WEB-1 with emergency access."
    assert granted["sentence"] == "Huda opened the work item WEB-1 with emergency access."
    assert granted["reason"] == REASON
    assert [(each["redacted"], "reason" in each, "actor" in each) for each in log(another)] == [
        (True, False, False)
    ] * 2


@pytest.fixture
def fill(web, item):
    """`fill("text", "Signed in May")` gives the item a value of a new field of its project and returns the field."""

    def make(type, value, name=None, view=None, project=web, options=()):
        field = Field.objects.create(
            scope_type="project", project=project, type=type, name_en=name or type, name_ar=f"{name or type} ar"
        )
        made = [FieldOption.objects.create(field=field, name_en=each, color="#123456") for each in options]
        if view:
            FieldRole.objects.create(field=field, role=roles.builtin(view), can_view=True)
        if value is not None:
            raw = str(made[0].id) if made else value
            question = {"field_id": str(field.id), "type": type, "required": False}
            values.set(
                item.id,
                {str(field.id): raw},
                [{**question, "options": [{"id": o.id} for o in made]}],
                check_required=False,
            )
        return field

    return make


@pytest.mark.feature("custom_fields")
def test_its_custom_fields_are_shown_with_their_names(huda, mona, web, item, project, contents, fill):
    other = Issue.objects.create(name="Payroll run", project=project("SEC"))
    signed = fill("text", "Signed in May", name="Signed")
    stage = fill("dropdown", "x", name="Stage", options=("Review",))
    owner = fill("person", str(mona.id), name="Owner")
    paper = fill("file", str(FileAsset.objects.get(is_uploaded=True).id), name="Paper")
    blocked = fill("relation", str(other.id), name="Waits for")
    fill("text", "4,500", name="Salary band", view="manager")
    fill("text", None, name="Never filled")
    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    response = ask("GET", WEB_1)
    shown, text = response.json()["pz"], response.content.decode()

    assert [(each["id"], each["name"]["en"], each["can_edit"]) for each in shown["fields"]] == [
        (str(field.id), field.name_en, False) for field in (signed, stage, owner, paper, blocked)
    ]
    [option] = next(each for each in shown["fields"] if each["name"]["en"] == "Stage")["options"]
    assert (option["label"]["en"], option["color"]) == ("Review", "#123456")
    assert shown["values"] == {
        str(signed.id): "Signed in May",
        str(stage.id): option["id"],
        str(owner.id): str(mona.id),
        str(paper.id): {"id": str(FileAsset.objects.get(is_uploaded=True).id), "name": "contract.pdf", "size": 1200},
        str(blocked.id): {"private": True},
    }
    for hidden in ("Salary band", "4,500", "Never filled", "Payroll run", str(other.id), "SEC-1"):
        assert hidden not in text
    assert caller(huda)("POST", "items/values/read/", {"ids": [str(item.id)]}).json()["values"] == {}, (
        "the values are lent with the page alone"
    )

    seen = caller(mona)("GET", WEB_1).json()["pz"]
    assert "Salary band" in {each["name"]["en"] for each in seen["fields"]}, "she manages the project"
    assert not any(each["can_edit"] for each in seen["fields"]), "the page changes nothing"


def test_its_meeting_is_shown(huda, mona, item):
    now = timezone.now().replace(microsecond=0)
    person = {
        "kind": "invitee",
        "name": "Lina",
        "email": "lina@acme.example",
        "user_id": None,
        "answers": [{"question": "Topic", "answer": "The contract"}],
    }
    Meeting.objects.create(
        issue=item,
        starts_at=now,
        ends_at=now + timedelta(minutes=30),
        place_kind="online",
        place="Zoom",
        join_url="https://example.com/join",
        hosts=[{"name": "Mona", "user_id": str(mona.id)}],
        people=[person],
        more_people=2,
    )
    ask = caller(huda)
    assert ask("GET", WEB_1).status_code == 404
    ask("POST", OPEN, {"reason": REASON})
    meeting = ask("GET", WEB_1).json()["pz"]["meeting"]

    assert meeting == {
        "item_id": str(item.id),
        "starts_at": now.isoformat().replace("+00:00", "Z"),
        "ends_at": (now + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
        "place_kind": "online",
        "place": "Zoom",
        "join_url": "https://example.com/join",
        "join_state": "",
        "hosts": [{"name": "Mona", "user_id": str(mona.id)}],
        "people": [person],
        "more_people": 2,
        "moved": None,
        "cancelled": None,
        "emptied": "",
        "source": "manual",
        "set_in_calendly": False,
        "can_edit": False,
    }
    assert caller(mona)("GET", WEB_1).json()["pz"]["meeting"]["can_edit"] is False, "the page changes nothing"

    with freeze_time(ItemAccess.objects.get().expires_at):
        assert answer(ask("GET", WEB_1)) == not_found(), "it goes with the access"


def test_emergency_never_includes_a_role_limited_organization_field_or_its_file(huda, item, contents):
    file = FileAsset.objects.get(is_uploaded=True)
    field = Field.objects.create(scope_type="organization", type="file", name_en="Payroll file")
    FieldRole.objects.create(field=field, role=roles.builtin("admin"), can_view=True)
    values.set(
        item.id,
        {str(field.id): str(file.id)},
        [{"field_id": str(field.id), "type": "file", "required": False}],
        check_required=False,
    )
    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    page = ask("GET", WEB_1)
    assert page.status_code == 200
    for secret in ("Payroll file", str(field.id), str(file.id), "contract.pdf"):
        assert secret not in page.content.decode()
    assert answer(ask("GET", WEB_1 + f"?attachment={file.id}")) == not_found()


def test_item_pictures_only_while_live_and_only_from_its_description_and_comments(
    huda, mona, web, item, storage, make_user
):
    picture = b"\x89PNG\r\n\x1a\ncontent"
    comment = IssueComment.objects.create(actor=mona, project=web, issue=item)
    other = Issue.objects.create(name="Other", project=web)

    def upload(name, data=picture, **where):
        storage[name] = data
        return FileAsset.objects.create(
            workspace=web.workspace,
            project=web,
            attributes={"name": name, "type": "image/png"},
            is_uploaded=True,
            entity_type="COMMENT_DESCRIPTION" if "comment" in where else "ISSUE_DESCRIPTION",
            asset=name,
            **where,
        )

    first = upload("first", issue=item)
    second = upload("second", comment=comment)
    sibling = upload("elsewhere", issue=other)
    old = upload("old", issue=item)
    active = upload("bad.svg", b"<svg></svg>", issue=item)
    comment.comment_html = f'<img src="{second.id}">'
    comment.save()
    Issue.objects.filter(pk=item.id).update(
        description_html="".join(
            f'<image-component src="{file.id}"></image-component>' for file in (first, sibling, active)
        )
    )

    def path(file):
        return f"{WEB_1}?picture={file.id}"

    ask = caller(huda)
    assert answer(ask("GET", path(first))) == not_found()
    ask("POST", OPEN, {"reason": REASON})
    assert ask("GET", WEB_1)["Cache-Control"] == "private, no-store"
    for file in (first, second):
        response = ask("GET", path(file))
        assert response["Content-Type"] == "image/png"
        assert "no-store" in response["Cache-Control"]
        assert b"".join(response.streaming_content) == picture
    for file in (old, sibling, active):
        assert answer(ask("GET", path(file))) == not_found()
    comment.delete()
    assert answer(ask("GET", path(second))) == not_found()
    outsider = make_user("other-admin@example.com")
    give(outsider, "admin", ORG)
    assert answer(caller(outsider)("GET", path(first))) == not_found()
    assert entries("item_opened").count() == 1
    take(Grant.objects.get(role__key="admin", audience__in=audience.audiences_of(huda.id)))
    assert answer(ask("GET", path(first))) == not_found()


def test_an_admin_can_end_only_their_own_grant_immediately(huda, make_user, item, contents):
    other = make_user("other-admin@example.com")
    give(other, "admin", ORG)
    ask = caller(huda)
    ask("POST", OPEN, {"reason": REASON})
    assert answer(caller(other)("DELETE", OPEN)) == not_found()
    assert answer(ask("DELETE", "items/WEB-9/emergency-access/")) == not_found()
    [file] = ask("GET", WEB_1).json()["issue_attachments"]
    caller(other)("POST", OPEN, {"reason": REASON})
    assert ask("DELETE", OPEN).status_code == 204
    assert answer(ask("GET", WEB_1)) == not_found()
    assert answer(ask("GET", file["asset_url"].removeprefix("/api/pz/"))) == not_found()
    assert answer(ask("DELETE", OPEN)) == not_found()
    assert caller(other)("GET", WEB_1).status_code == 200
    event = entries("ended").get()
    assert (event.actor_id, event.target_id) == (huda.id, str(item.id))
    assert ask("POST", OPEN, {"reason": REASON}).status_code == 201


def test_no_active_manager_notifies_other_admins_without_sharing_content(huda, mona, make_user, item):
    another = make_user("other-admin@example.com")
    give(another, "admin", ORG)
    give(make_user("auditor@example.com"), ["org.emergency.use"], ORG)
    mona.is_active = False
    mona.save()
    response = caller(huda)("POST", OPEN, {"reason": REASON})
    assert response.status_code == 201, response.content
    notice = Notification.objects.get()
    assert notice.receiver_id == another.id and notice.entity_identifier is None
    assert "no active manager" in notice.data["pz"]["text"]
    assert notice.data["pz"]["open"] is None
    for secret in (REASON, item.name, "WEB-1", str(item.pk)):
        assert secret not in str(notice.data)
    assert entries("granted").get().after["admins_notified"] == 1
