# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""A program does what people do in the app, from beginning to end, with nothing but the public addresses. Every answer
has to be what the reference says. With `--learn` the answers are written down instead (see `tests/learn.py`)."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.api.reference import names, operations, shapes
from projectzero.org.tokens import v1
from projectzero.tests.desk import answers, desk, person, publish, send, step, with_steps  # noqa: F401
from projectzero.tests.flows import graph, node, settle
from projectzero.tests.give import ORG, give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import program
from plane.db.models import (
    IntakeIssue,
    IssueDescriptionVersion,
    Notification,
    PageVersion,
    UserFavorite,
    UserRecentVisit,
    WorkspaceMemberInvite,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


@pytest.fixture
def described():
    return {(one["method"], one["path"]): one for one in operations()}


@pytest.fixture
def program_of(described, request):
    """`program_of(sara)("POST", "projects/…/labels", {…})`: the answer, which has to work and to be as described."""
    learning = request.config.getoption("--learn")

    def of(user):
        call = program(user)

        def run(method, path, body=None, **headers):
            answer = call(method, path, body, **headers)
            assert answer.status_code < 400, (method, path, answer.status_code, answer.content[:600])
            is_json = answer.get("Content-Type", "").startswith("application/json") and answer.content
            data = json.loads(answer.content) if is_json else None
            row = v1.row_of(answer.wsgi_request.resolver_match.route, method)
            if data is not None and not learning:
                said = {one["status"]: one["schema"] for one in described[method, names.path_of(row)]["answers"]}
                assert answer.status_code in said, (method, path)
                assert sorted(set(shapes.unknown(said[answer.status_code], data))) == [], (method, path)
            return data

        return run

    return of


@pytest.fixture
def do(office, program_of):
    """The program of Sara, who manages the project and the organization."""
    give(office.sara, "manager", {"project": office.web.id})
    give(office.sara, "admin", ORG)
    return program_of(office.sara)


@pytest.fixture
def web(office):
    return f"projects/{office.web.id}"


@pytest.fixture
def make(do, web):
    """`make("Banner")`: the ID of a new work item."""
    return lambda name, **more: do("POST", f"{web}/work-items", {"name": name, **more})["id"]


def test_a_work_item_and_what_hangs_on_it(office, do, web, make):
    item, other, third = make("Banner"), make("Flyer"), make("Poster")
    at = f"{web}/work-items/{item}"

    link = do("POST", f"{at}/links", {"url": "https://example.com/a", "title": "Plan"})["id"]
    do("PATCH", f"{at}/links/{link}", {"url": "https://example.com/b", "title": "Plan B"})
    do("GET", f"{at}/links")
    do("DELETE", f"{at}/links/{link}")

    comment = do("POST", f"{at}/comments", {"comment_html": "<p>Ready.</p>"})["id"]
    assert [row["id"] for row in do("GET", f"{at}/history?activity_type=issue-comment")["results"]] == [comment]
    do("POST", f"{web}/comments/{comment}/reactions", {"reaction": "128077"})
    do("PATCH", f"{at}/comments/{comment}", {"comment_html": "<p>Not yet.</p>"})
    do("GET", f"{web}/comments/{comment}/reactions")
    do("DELETE", f"{web}/comments/{comment}/reactions/128077")
    do("DELETE", f"{at}/comments/{comment}")

    do("POST", f"{at}/reactions", {"reaction": "128077"})
    do("GET", f"{at}/reactions")
    do("DELETE", f"{at}/reactions/128077")

    do("POST", f"{at}/sub-items", {"sub_issue_ids": [other]})
    assert [row["id"] for row in do("GET", f"{at}/sub-items")["sub_issues"]] == [other]
    do("POST", f"{at}/relations", {"relation_type": "blocked_by", "issues": [third]})
    assert [row["id"] for row in do("GET", f"{at}/relations")["blocked_by"]] == [third]
    do("POST", f"{at}/relations/remove", {"related_issue": third})
    assert do("GET", f"{at}/relations")["blocked_by"] == []
    kinds = ("duplicate", "relates_to", "start_before", "start_after", "finish_before", "finish_after")
    for kind in kinds:
        do("POST", f"{at}/relations", {"relation_type": kind, "issues": [make(kind)]})
    found = do("GET", f"{at}/relations")
    assert [kind for kind in kinds if len(found[kind]) != 1] == []

    if do("GET", f"{at}/subscribe")["subscribed"]:
        do("DELETE", f"{at}/subscribe")
    do("POST", f"{at}/subscribe")
    do("DELETE", f"{at}/subscribe")

    do("GET", f"{at}/meta")
    do("GET", f"{at}/history")
    do("PATCH", at, {"state_id": str(office.web.states["completed"].id), "assignee_ids": [str(office.lina.id)]})
    do("POST", f"{at}/archive")
    do("GET", f"{at}/archive")
    assert [row["id"] for row in do("GET", f"{web}/archived-work-items")["results"]] == [item]
    assert do("GET", f"{web}/deleted-work-items")["results"] == [item]
    do("DELETE", f"{at}/archive")
    do("POST", f"{web}/work-items/archive-several", {"issue_ids": [item]})
    do("DELETE", f"{web}/work-items/delete-several", {"issue_ids": [other]})
    do("DELETE", f"{web}/work-items/{third}")


def test_the_versions_of_a_description(office, do, web, make):
    item = make("Banner", description_html="<p>One</p>")
    columns = {"workspace": office.workspace, "project": office.web, "owned_by": office.sara}
    version = IssueDescriptionVersion.objects.create(issue_id=item, description_html="<p>One</p>", **columns)
    at = f"{web}/work-items/{item}/description-versions"
    assert [row["id"] for row in do("GET", at)["results"]] == [str(version.id)]
    assert do("GET", f"{at}/{version.id}")["description_html"] == "<p>One</p>"


def test_a_file_of_a_work_item(do, web, make, monkeypatch):
    monkeypatch.setattr("plane.app.views.issue.attachment.get_asset_object_metadata", _later)
    at = f"{web}/work-items/{make('Banner')}/attachments"
    begun = do("POST", at, {"name": "plan.pdf", "type": "application/pdf", "size": 48213})
    assert {"upload_data", "asset_id"} <= begun.keys()
    do("PATCH", f"{at}/{begun['asset_id']}")
    assert len(do("GET", at)["results"]) == 1
    do("GET", f"{at}/{begun['asset_id']}")
    do("DELETE", f"{at}/{begun['asset_id']}")


class _later:  # noqa: N801
    """The job that reads what the storage knows of a file."""

    delay = staticmethod(lambda *args, **kwargs: None)


def test_pictures(office, do, web, make, monkeypatch):
    monkeypatch.setattr("plane.app.views.asset.v2.get_asset_object_metadata", _later)
    picture = {"name": "a.png", "type": "image/png", "size": 100}
    item = make("Banner")
    begun = do("POST", f"{web}/files", {**picture, "entity_type": "ISSUE_DESCRIPTION", "entity_identifier": item})
    do("PATCH", f"{web}/files/{begun['asset_id']}")
    do("GET", f"{web}/files/{begun['asset_id']}")
    do("GET", f"files/check/{begun['asset_id']}")
    do("DELETE", f"{web}/files/{begun['asset_id']}")
    begun = do("POST", "files", {**picture, "entity_type": "PROJECT_COVER", "entity_identifier": str(office.web.id)})
    do("PATCH", f"files/{begun['asset_id']}")
    do("GET", f"files/{begun['asset_id']}")
    do("GET", f"files/download/{begun['asset_id']}")
    do("GET", f"{web}/files/download/{begun['asset_id']}")
    begun = do("POST", "me/files", {**picture, "entity_type": "USER_AVATAR"})
    do("PATCH", f"me/files/{begun['asset_id']}")
    do("DELETE", f"me/files/{begun['asset_id']}")


def test_types_of_work_in_a_project(do, web):
    kinds = [{"name_en": name, "name_ar": "", "is_milestone": False} for name in ("Order", "Print")]
    first, second = (do("POST", f"{web}/task-types", kind)["id"] for kind in kinds)
    rows = do("PUT", f"{web}/task-types", {"order": [second, first]})["results"]
    assert [row["id"] for row in rows] == [second, first]
    do("PUT", f"{web}/task-types/{first}", {**kinds[0], "is_active": False})
    do("GET", f"{web}/task-types")


def test_labels_and_states_of_a_project(do, web):
    label = do("POST", f"{web}/labels", {"name": "Print", "color": "#3366FF"})["id"]
    do("PATCH", f"{web}/labels/{label}", {"name": "Printing"})
    do("GET", f"{web}/labels")
    do("DELETE", f"{web}/labels/{label}")

    state = do("POST", f"{web}/states", {"name": "Checking", "group": "started", "color": "#3366FF"})["id"]
    do("PATCH", f"{web}/states/{state}", {"name": "In review"})
    do("GET", f"{web}/states")
    do("GET", f"{web}/states/{state}")
    do("DELETE", f"{web}/states/{state}")
    waiting = do("POST", f"{web}/states", {"name": "Next", "group": "unstarted", "color": "#3366FF"})["id"]
    do("POST", f"{web}/states/{waiting}/mark-default")


def test_a_cycle(office, do, web, make):
    item, other = make("Banner", assignee_ids=[str(office.sara.id)]), make("Flyer")
    days = {"start_date": "2030-01-07", "end_date": "2030-01-18"}
    assert do("POST", f"{web}/cycles/date-check", days)["status"] is True
    cycle = do("POST", f"{web}/cycles", {"name": "Sprint 1", **days})["id"]
    later = {"name": "Sprint 2", "start_date": "2030-02-04", "end_date": "2030-02-15"}
    after = do("POST", f"{web}/cycles", later)["id"]
    at = f"{web}/cycles/{cycle}"
    do("PATCH", at, {"name": "Sprint one"})
    do("POST", f"{at}/work-items", {"issues": [item, other]})
    assert len(do("GET", f"{at}/work-items")["results"]) == 2
    do("DELETE", f"{at}/work-items/{other}")
    do("GET", f"{web}/cycles")
    do("GET", at)
    do("GET", f"{at}/progress")
    do("GET", f"{at}/analytics")
    today = timezone.now().date()
    around = {"start_date": str(today - timedelta(days=3)), "end_date": str(today + timedelta(days=3))}
    now = do("POST", f"{web}/cycles", {"name": "Sprint now", **around})["id"]
    do("POST", f"{web}/cycles/{now}/work-items", {"issues": [make("Poster", assignee_ids=[str(office.sara.id)])]})
    assert {row["id"] for row in do("GET", "cycles")["results"]} >= {cycle, after, now}
    assert do("GET", f"people/{office.sara.id}/stats")["present_cycles"]
    assert do("GET", "search?search=Sprint&workspace_search=true")["results"]["cycle"]
    do("POST", f"{at}/transfer", {"new_cycle_id": after})
    assert len(do("GET", f"{web}/cycles/{after}/work-items")["results"]) == 1

    old = do("POST", f"{web}/cycles", {"name": "Sprint 0", "start_date": "2035-01-08", "end_date": "2035-01-19"})["id"]
    label = do("POST", f"{web}/labels", {"name": "Print", "color": "#aa0000"})["id"]
    printed = make("Flyer", assignee_ids=[str(office.sara.id)], label_ids=[label])
    do("POST", f"{web}/cycles/{old}/work-items", {"issues": [printed]})
    assert do("GET", f"{web}/cycles/{old}/analytics?type=issues")["labels"]
    do("PATCH", f"{web}/cycles/{old}", {"start_date": "2020-01-06", "end_date": "2020-01-17"})
    do("POST", f"{web}/cycles/{old}/archive")
    assert [row["id"] for row in do("GET", f"{web}/archived-cycles")["results"]] == [old]
    do("GET", f"{web}/archived-cycles/{old}")
    do("DELETE", f"{web}/cycles/{old}/archive")
    do("DELETE", f"{web}/cycles/{old}")


def test_a_module(office, do, web, make):
    item = make("Banner")
    module = do("POST", f"{web}/modules", {"name": "Print", "status": "completed"})["id"]
    at = f"{web}/modules/{module}"
    do("PATCH", at, {"name": "Printing", "member_ids": [str(office.lina.id)]})
    do("GET", f"{web}/modules")
    link = do("POST", f"{at}/links", {"url": "https://example.com/a", "title": "Plan"})["id"]
    assert do("GET", at)["link_module"]
    assert [row["id"] for row in do("GET", "modules")["results"]] == [module]
    assert do("GET", "search?search=Print&workspace_search=true")["results"]["module"]
    do("PATCH", f"{at}/links/{link}", {"url": "https://example.com/a", "title": "Prices"})
    do("DELETE", f"{at}/links/{link}")
    do("POST", f"{at}/work-items", {"issues": [item]})
    assert len(do("GET", f"{at}/work-items")["results"]) == 1
    do("DELETE", f"{at}/work-items/{item}")
    do("POST", f"{web}/work-items/{item}/modules", {"modules": [module], "removed_modules": []})
    do("POST", f"{at}/archive")
    assert [row["id"] for row in do("GET", f"{web}/archived-modules")["results"]] == [module]
    do("POST", f"{at}/links", {"url": "https://example.com/a", "title": "Plan"})
    do("GET", f"{web}/archived-modules/{module}")
    do("DELETE", f"{at}/archive")
    do("DELETE", at)


def test_an_estimate_scale(do, web, make):
    points = [{"key": 1, "value": "1"}, {"key": 2, "value": "2"}]
    scale = do(
        "POST", f"{web}/estimates", {"estimate": {"name": "Points", "type": "points"}, "estimate_points": points}
    )
    at = f"{web}/estimates/{scale['id']}"
    first, second = scale["points"]
    changed = [{"id": first["id"], "key": 1, "value": "1.5"}]
    do("PATCH", at, {"estimate": {"name": "Size", "type": "points"}, "estimate_points": changed})
    do("GET", f"{web}/estimates")
    do("GET", at)
    third = do("POST", f"{at}/points", {"key": 3, "value": "3"})["id"]
    do("PATCH", f"{at}/points/{third}", {"key": 3, "value": "5"})
    do("PATCH", web, {"estimate": scale["id"]})
    assert [row["id"] for row in do("GET", "estimates")["results"]] == [scale["id"]]
    make("Banner", estimate_point=second["id"])
    # The ones after it move up.
    assert do("DELETE", f"{at}/points/{second['id']}", {"new_estimate_id": third})["results"][0]["id"] == third
    do("DELETE", at)


def test_a_doc(office, do, web):
    doc = do("POST", f"{web}/docs", {"name": "Handbook", "description_html": "<p>One</p>"})["id"]
    at = f"{web}/docs/{doc}"
    do("PATCH", at, {"name": "Guide"})
    do("PATCH", f"{at}/content", {"description_html": "<p>Two</p>"})
    do("GET", at)
    do("GET", f"{web}/docs")
    version = PageVersion.objects.create(
        workspace=office.workspace, page_id=doc, owned_by=office.sara, description_html="<p>One</p>"
    )
    assert str(version.id) in [row["id"] for row in do("GET", f"{at}/versions")["results"]]
    do("GET", f"{at}/versions/{version.id}")
    do("POST", f"{at}/duplicate")
    do("POST", f"{at}/access", {"access": 1})
    do("POST", f"{at}/lock")
    do("DELETE", f"{at}/lock")
    do("POST", f"{at}/archive")
    do("DELETE", f"{at}/archive")
    do("POST", f"{at}/archive")
    do("DELETE", at)


def test_the_intake(office, do, web):
    do("PATCH", web, {"inbox_view": True})
    first = do("POST", f"{web}/intake", {"issue": {"name": "New logo", "priority": "low"}})
    item = first["issue"]["id"]
    at = f"{web}/intake/{item}"
    do("GET", f"{web}/intake")
    do("GET", f"{web}/intake/state")
    do("GET", at)
    version = IssueDescriptionVersion.objects.create(
        workspace=office.workspace, project=office.web, issue_id=item, owned_by=office.sara
    )
    do("GET", f"{at}/description-versions")
    do("GET", f"{at}/description-versions/{version.id}")
    do("PATCH", at, {"issue": {"name": "Another logo"}})
    do("PATCH", at, {"status": 1})
    assert IntakeIssue.objects.get(issue_id=item).status == 1
    other = do("POST", f"{web}/intake", {"issue": {"name": "Old logo"}})["issue"]["id"]
    assert do("GET", "search?search=Old&workspace_search=true")["results"]["intake"]
    do("PATCH", f"{web}/intake/{other}", {"status": 2, "duplicate_to": item})
    assert do("GET", f"{web}/intake/{other}")["duplicate_issue_detail"]["id"] == item
    do("DELETE", f"{web}/intake/{other}")


def test_what_is_only_for_oneself(office, do, web, make):
    draft = do("POST", "me/drafts", {"name": "Banner", "project_id": str(office.web.id)})["id"]
    label = do("POST", f"{web}/labels", {"name": "Print"})["id"]
    more = {"assignee_ids": [str(office.sara.id)], "label_ids": [label]}
    do("PATCH", f"me/drafts/{draft}", {"name": "Big banner", **more})
    do("GET", "me/drafts")
    do("POST", f"me/drafts/{draft}/publish", {"name": "Big banner", **more})
    draft = do("POST", "me/drafts", {"name": "Flyer"})["id"]
    do("DELETE", f"me/drafts/{draft}")

    folder = do("POST", "me/favorites", {"entity_type": "folder", "is_folder": True, "name": "Now"})["id"]
    star = {"entity_type": "project", "entity_identifier": str(office.web.id), "project_id": str(office.web.id)}
    favorite = do("POST", "me/favorites", star)["id"]
    do("PATCH", f"me/favorites/{favorite}", {"parent": folder})
    do("GET", "me/favorites")
    assert [row["id"] for row in do("GET", f"me/favorites/{folder}/group")["results"]] == [favorite]
    do("DELETE", f"me/favorites/{folder}")
    assert not UserFavorite.objects.filter(user=office.sara).exists()

    item = make("Banner")
    notice = Notification.objects.create(
        workspace=office.workspace,
        project=office.web,
        receiver=office.sara,
        triggered_by=office.lina,
        entity_identifier=item,
        entity_name="issue",
        title="Lina changed the state",
        sender="in_app:issue_activities:assigned",
        data={
            "issue": {"id": item, "name": "Banner", "identifier": "WEB", "sequence_id": 1},
            "issue_activity": {"id": item, "verb": "updated", "field": "state", "new_value": "Done"},
        },
    )
    at = f"me/notifications/{notice.id}"
    assert str(notice.id) in [row["id"] for row in do("GET", "me/notifications")["results"]]
    do("GET", "me/notifications/unread")
    do("PATCH", at, {"snoozed_till": "2030-01-07T09:00:00Z"})
    do("POST", f"{at}/read")
    do("DELETE", f"{at}/read")
    do("POST", f"{at}/archive")
    do("DELETE", f"{at}/archive")
    do("POST", "me/notifications/mark-all-read", {"type": "assigned"})

    call = {"title": "Call the print shop", "due_on": "2030-01-07", "remind_at": "2030-01-07T09:00:00Z"}
    steps = {"checklist": [{"text": "Find the number"}], "repeat": {"unit": "week", "every": 2, "days": [0]}}
    task = do("POST", "me/personal-tasks", {**call, **steps})["id"]
    do("PATCH", f"me/personal-tasks/{task}", {"done": True})
    do("GET", "me/personal-tasks")
    do("DELETE", f"me/personal-tasks/{task}")

    sticky = do("POST", "me/stickies", {"name": "Fair", "description_html": "<p>Sizes</p>"})["id"]
    do("PATCH", f"me/stickies/{sticky}", {"name": "Fairs"})
    do("GET", "me/stickies")
    do("DELETE", f"me/stickies/{sticky}")


def test_who_is_in_a_project(office, do, web):
    marketing = do("POST", "departments", {"name": {"en": "Marketing", "ar": "التسويق"}, "code": "MKT"})["id"]
    do("POST", f"departments/{marketing}/members", {"person": str(office.lina.id)})
    do("GET", "timezones")
    do("GET", f"{web}/members/me")
    members = {row["member"]: row["id"] for row in do("GET", f"{web}/members")["results"]}
    at = f"{web}/members/{members[str(office.vera.id)]}"
    do("GET", at)
    do("PATCH", at, {"role": 15})
    do("DELETE", at)
    do("POST", f"{web}/members", {"members": [{"member_id": str(office.vera.id), "role": 5}]})
    people = {row["member"]["id"]: row["id"] for row in do("GET", "members")["results"]}
    do("PATCH", f"members/{people[str(office.lina.id)]}", {"pz": {"manager": str(office.adam.id)}})


def test_statuses_labels_and_fields_for_many_projects(office, do, web):
    place = {"organization": True}
    made = do("POST", "status-sets", {"place": place, "name": {"en": "Design work", "ar": "أعمال التصميم"}})
    at = f"status-sets/{made['id']}"
    do("PATCH", at, {"name": {"en": "Design", "ar": "التصميم"}})
    status = {"name": {"en": "Check", "ar": "تحقق"}, "color": "#3366FF", "group": "started"}
    statuses = do("POST", f"{at}/statuses", status)["statuses"]
    check = statuses[-1]["id"]
    do("PATCH", f"{at}/statuses/{check}", {"name": {"en": "Review", "ar": "مراجعة"}})
    do("PUT", f"{at}/order", {"statuses": [row["id"] for row in reversed(statuses)]})
    do("DELETE", f"{at}/statuses/{check}")
    do("GET", f'status-sets?place={{"project":"{office.web.id}"}}')
    preview = do("GET", f"{web}/status-set/preview?set={made['id']}")
    chosen = [row["id"] for row in statuses if row["id"] != check]
    moves = {row["from"]["id"]: row["to"]["id"] if row["to"] else chosen[0] for row in preview["map"]}
    do("PUT", f"{web}/status-set", {"set": made["id"], "token": preview["token"], "map": moves})
    other = do("POST", "status-sets", {"place": place, "name": {"en": "Print", "ar": "الطباعة"}})["id"]
    do("DELETE", f"status-sets/{other}")

    label = do("POST", "labels", {"place": place, "name": {"en": "Print", "ar": "طباعة"}, "color": "#3366FF"})["id"]
    do("PATCH", f"labels/{label}", {"name": {"en": "Printing", "ar": "الطباعة"}})
    do("GET", 'labels?place={"organization":true}')
    do("DELETE", f"labels/{label}?force=1")

    names = {"en": "Supplier", "ar": "المورّد"}
    options = [{"label": {"en": name, "ar": ""}} for name in ("North", "South")]
    body = {"scope": {"project": str(office.web.id)}, "type": "dropdown", "name": names, "options": options}
    field = do("POST", "fields", body)["id"]
    assert do("GET", f"automation/options?project={office.web.id}")["fields"]
    do("PATCH", f"fields/{field}", {"required": False})
    do("GET", f'fields?place={{"project":"{office.web.id}"}}')
    do("DELETE", f"fields/{field}?confirm=1")
    do("POST", f"fields/{field}/restore")


def test_clients_and_money(office, do, web):
    client = do("POST", "clients", {"name": "North Trading"})["id"]
    do("PUT", f"{web}/clients", {"clients": [client]})
    do("GET", f"{web}/clients")
    do("POST", f"clients/{client}/archive")
    do("POST", f"clients/{client}/restore")
    do("PUT", f"{web}/clients", {"clients": []})
    do("DELETE", f"clients/{client}")
    do("GET", f"{web}/reports/widgets")

    money = {"amount": "450.00", "currency": "SAR"}
    do("PUT", f"{web}/budget", money)
    spent = do("POST", f"{web}/budget/expenses", {**money, "spent_on": "2026-05-25", "note": "Samples"})
    expense = f"{web}/budget/expenses/{spent['expenses'][0]['id']}"
    do("PUT", expense, {**money, "spent_on": "2026-05-26", "note": "Samples"})
    rate = {**money, "user_id": str(office.lina.id), "starts_on": "2040-01-01"}
    rates = do("POST", f"{web}/budget/rates", rate)["rates"]
    do("PUT", f"{web}/budget/rates/{rates[0]['id']}", {**rate, "amount": "500.00"})


def test_what_the_managers_look_at(office, do, make):
    make("Banner", assignee_ids=[str(office.lina.id)])
    assert do("GET", f"people/{office.lina.id}/work-items")["results"]
    assert do("GET", f"people/{office.lina.id}/stats")["state_distribution"]
    do("GET", "overview")
    do("GET", "workload")
    assert do("GET", "workload/without-dates")["tasks"]
    do("GET", "workload/without-estimate")
    do("GET", "workload/places")
    do("GET", "audit/actions")
    do("GET", "audit")
    do("GET", "jobs/summary")
    do("GET", "analytics")
    do("GET", "analytics/charts?type=custom-work-items&x_axis=PRIORITY")
    do("GET", "search?search=Banner&workspace_search=true")
    for kind, words in (("issue", "Ban"), ("project", "Web"), ("user_mention", "Lin")):
        assert do("GET", f"search/suggestions?query={words}&query_type={kind}")[kind]


def test_views(office, do, web):
    urgent = {"name": "Urgent", "rich_filters": {"priority__in": "urgent,high"}, "pz": {"sharing": "everyone"}}
    for views in (f"{web}/views", "organization-views"):
        view = do("POST", views, urgent)["id"]
        do("PATCH", f"{views}/{view}", {"name": "Most urgent"})
        do("PUT", f"{views}/{view}", urgent)
        assert view in [row["id"] for row in do("GET", views)["results"]]
        do("GET", f"{views}/{view}")
        do("GET", "views")
        do("GET", "search?search=urgent&workspace_search=true")
        do("DELETE", f"{views}/{view}")


def test_a_dashboard(do, make):
    make("Banner", priority="high")
    dashboard = do("POST", "dashboards", {"name": {"en": "Work", "ar": "العمل"}})["id"]
    cards = f"dashboards/{dashboard}/cards"
    spec = {"source": "work_items", "measures": [{"fn": "count"}]}
    card = {"kind": "number", "title": "Work items", "layout": {"x": 0, "y": 0, "w": 3, "h": 2}, "spec": spec}
    made = do("POST", cards, card)["id"]
    do("PATCH", f"{cards}/{made}", {"title": "All work items"})
    do("POST", f"{cards}/{made}/data", {})
    by_priority = {**spec, "group_by": {"key": "priority"}}
    assert do("POST", "dashboards/preview", {"kind": "bar", "spec": by_priority, "filters": {}})["groups"]
    done = {"fn": "sum", "key": "completed_items"}
    share = {**by_priority, "measures": [*spec["measures"], done], "combine": "divide"}
    assert do("POST", "dashboards/preview", {"kind": "table", "spec": share})["combined"]
    do("DELETE", f"{cards}/{made}")
    do("DELETE", f"dashboards/{dashboard}")


def test_the_timeline_and_timers(do, web, make):
    first, second = make("Print", start_date="2030-01-07", target_date="2030-01-11"), make("Send")
    do("POST", "timeline", {"action": "link", "from": first, "to": second})
    assert len(do("POST", "timeline", {"action": "read", "ids": [first, second]})["edges"]) == 1
    was = {"start_date": "2030-01-07", "target_date": "2030-01-11"}
    moved = {"id": first, "start_date": "2030-01-14", "target_date": "2030-01-18", "previous": was}
    do("POST", "timeline", {"action": "preview", **moved})
    do("POST", "timeline", {"action": "move", **moved})
    do("POST", "timeline", {"action": "unlink", "from": first, "to": second})

    do("PATCH", web, {"is_time_tracking_enabled": True})
    entry = do("POST", f"work-items/{first}/time/timer")["entry"]["id"]
    do("POST", "time/timer/pause", {"entry_id": entry})
    do("POST", "time/timer/resume", {"entry_id": entry})
    do("POST", "time/timer/stop", {"entry_id": entry, "note": "Printed"})
    do("GET", f"{web}/time/lock")


def test_an_automation(office, do):
    steps = graph(node("n1", "manual"), node("n2", "set_values", rows=[{"name": "word", "value": "a"}]))
    flow = do("POST", "automation/flows", {"place": {"project": str(office.web.id)}, "name": "Hello", "graph": steps})
    at = f"automation/flows/{flow['id']}"
    do("POST", f"{at}/test", {"updated_at": flow["updated_at"], "trigger": "n1"})
    do("GET", f"{at}/examples?trigger=n1")
    live = do("POST", f"{at}/publish", {"updated_at": flow["updated_at"]})
    run = do("POST", f"{at}/run", {})["id"]
    do("POST", f"automation/runs/{run}/cancel")
    do("POST", f"automation/runs/{run}/again")
    do("GET", f"{at}/runs")
    do("GET", f"{at}/versions")
    do("POST", f"{at}/versions/1/restore", {"updated_at": live["updated_at"]})
    do("POST", f"{at}/state", {"state": "off"})
    do("DELETE", at)


def test_an_automation_that_asks_somebody(office, do, program_of):
    asks = node("n2", "ask_approval", people=[{"kind": "person", "id": str(office.adam.id)}], title="Order boxes?")
    body = {"place": {"project": str(office.web.id)}, "name": "Boxes", "graph": graph(node("n1", "manual"), asks)}
    flow = do("POST", "automation/flows", body)
    do("POST", f"automation/flows/{flow['id']}/publish", {"updated_at": flow["updated_at"]})
    do("POST", f"automation/flows/{flow['id']}/run", {})
    settle()
    adam = program_of(office.adam)
    [question] = adam("GET", "automation/approvals")["results"]
    told = {one["data"]["pz"]["kind"]: one for one in adam("GET", "me/notifications")["results"]}
    assert told["auto.approval"]["data"]["pz"]["until_done"] and told["auto.approval"]["read_at"] is None
    adam("GET", f"automation/approvals/{question['id']}")
    adam("POST", f"automation/approvals/{question['id']}", {"approve": True, "note": "The small ones."})


def test_who_works_here(office, do):
    names = {"en": "Marketing", "ar": "التسويق"}
    department = do("POST", "departments", {"name": names, "code": "MKT"})["id"]
    at, lina = f"departments/{department}", str(office.lina.id)
    do("PATCH", at, {"name": {"en": "Marketing and sales", "ar": "التسويق والمبيعات"}})
    do("POST", f"{at}/members", {"person": lina})
    do("GET", f"{at}/members")
    team = do("POST", "teams", {"name": {"en": "Design", "ar": "التصميم"}, "department": department})["id"]
    do("POST", f"teams/{team}/members", {"person": lina})
    assert do("GET", "audience-options")["results"]
    do("GET", "workload/places")

    person = f"people/{lina}"
    do("PATCH", person, {"locale": "ar"})
    assert do("GET", person)["teams"]
    today = timezone.now().date()
    do("PUT", f"{person}/hours", {"hours_per_week": 30, "starts_on": str(today)})
    assert do("GET", f"{person}/hours")["rows"]
    do("PUT", f"{person}/leave", {"starts_on": str(today), "ends_on": str(today + timedelta(days=4))})
    assert do("GET", "people/away")["results"]
    do("DELETE", f"{at}/members", {"person": lina})
    do("DELETE", f"{person}/leave")

    helper = {"name": {"en": "Helper", "ar": "مساعد"}, "permissions": ["project.money.read"]}
    role = do("POST", "roles", helper)["id"]
    do("GET", "roles")
    place, audience = {"project": str(office.web.id)}, [{"kind": "person", "id": lina}]
    grant = do("POST", "grants", {"role": role, "place": place, "audience": audience})["id"]
    do("PATCH", f"grants/{grant}", {"role": role})
    do("DELETE", f"grants/{grant}")

    WorkspaceMemberInvite.objects.create(workspace=office.workspace, email="new@example.com", token="x", role=15)
    [row] = do("GET", "invitations")["results"]
    do("DELETE", f"invitations/{row['id']}")
    do("POST", f"{person}/deactivate", {"confirm": False})
    do("POST", f"{person}/deactivate", {"confirm": True})
    do("POST", f"{person}/reactivate")


def test_the_lists_of_the_organization(office, do, web, make):
    for path in ("places", "portal/departments", "forms", "template-runs", "template-schedules", "me/quick-links"):
        do("GET", path)
    for path in ("branding", "forms"):
        do("GET", f"settings/{path}")
    do("GET", f"{web}/imports")
    do("PATCH", "organization", {"name": "Northwind Trading"})
    link = do("POST", "me/quick-links", {"title": "Prices", "url": "https://example.com/prices"})["id"]
    assert [row["id"] for row in do("GET", "me/quick-links")["results"]] == [link]
    seen = {
        "project": str(office.web.id),
        "issue": make("Banner", assignee_ids=[str(office.sara.id)]),
        "page": do("POST", f"{web}/docs", {"name": "Handbook"})["id"],
    }
    for kind, id in seen.items():
        place = {"workspace": office.workspace, "project": office.web, "entity_identifier": id}
        UserRecentVisit.objects.create(user=office.sara, entity_name=kind, **place)
    assert {row["entity_data"]["id"] for row in do("GET", "me/recent")["results"]} == {*seen.values()}
    assert do("GET", "me")["token"]["areas"]["work"] == "write"
    do("PATCH", f"me/quick-links/{link}", {"title": "Our prices", "url": "https://example.com/prices"})
    do("POST", f"{web}/archive")
    do("DELETE", f"{web}/archive")


def test_a_form_that_reminds(office, do):
    form = do("POST", "forms", {"example": "event"})
    at = f"forms/{form['id']}"
    who = {"who": "chosen", "anonymous": False}
    lina = [{"kind": "person", "id": str(office.lina.id)}]
    changed = do("PATCH", at, {"revision": form["revision"], "settings": who, "audience": lina})
    assert changed["revision"] >= form["revision"]
    do("POST", f"{at}/publish")
    do("POST", f"{at}/remind")
    assert [row["id"] for row in do("GET", "forms")["results"]] == [form["id"]]


def test_a_template_once_and_again_and_again(office, do, web, make):
    source = {"source": {"kind": "work_item", "id": make("Weekly report")}, "name": {"en": "Report", "ar": "تقرير"}}
    template, place = do("POST", "templates/from", source)["id"], {"project": str(office.web.id)}
    run = {"target": place, "rows": [{}]}
    do("POST", f"templates/{template}/preview", run)
    do("POST", f"templates/{template}/runs", run, **{"Idempotency-Key": "once"})
    assert do("GET", "template-runs")["results"]
    repeating = {"template": template, **place, "after_done_days": 3}
    made = do("POST", "template-schedules", repeating)["id"]
    assert [row["id"] for row in do("GET", "template-schedules")["results"]] == [made]
    do("GET", f"template-schedules/{made}")
    do("DELETE", f"template-schedules/{made}")


def test_a_request_that_somebody_approves(desk, program_of):
    form = with_steps(step("Manager", person(desk.omar)), step("Budget", person(desk.mona)))
    laptop = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
    asker, approver = program_of(desk.sara), program_of(desk.omar)
    asker("GET", f"portal/types/{laptop.id}")
    draft = {"type": str(laptop.id), "title": "Laptop", "answers": json.loads(json.dumps(answers(laptop), default=str))}
    request = asker("POST", "requests", draft)["id"]
    assert len(asker("POST", f"requests/{request}/submit", **{"Idempotency-Key": "once"})["steps"]) == 2
    asker("GET", f"requests/{request}")
    [waiting] = approver("GET", "me/approvals")["results"]
    approver("POST", f"approvals/{waiting['pz']['assignment']['id']}/decide", {"decision": "approve"})
    asker("GET", f"requests/{request}")
    asker("GET", f"requests/{request}/activity")
    asker("GET", "me/requests")


def test_a_request_that_several_work_on(desk, program_of):
    asker, resolver = program_of(desk.sara), program_of(desk.omar)
    sent = f"requests/{send(desk.sara, desk.laptop).pk}"
    resolver("POST", f"{sent}/take")
    resolver("POST", f"{sent}/join")
    note = resolver("POST", f"{sent}/comments", {"body": "<p>On Monday.</p>", "private": False})["id"]
    resolver("PATCH", f"{sent}/comments/{note}", {"body": "<p>On Tuesday.</p>"})
    resolver("POST", f"{sent}/leave")
    resolver("POST", f"{sent}/take")
    resolver("POST", f"{sent}/resolve")
    asker("POST", f"{sent}/rating", {"score": 5, "comment": "Fast."})
