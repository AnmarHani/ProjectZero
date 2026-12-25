# SPDX-License-Identifier: AGPL-3.0-only

"""Items in different projects can be related. Who cannot open the other one learns nothing of it, not even that it
exists."""

import io
import json
import uuid
import zipfile
from types import SimpleNamespace

import pytest
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.core.errors import not_found_response
from projectzero.org import changes, departments
from projectzero.org.access import plane_filters
from projectzero.tests.give import give, lend
from plane.app.serializers import IssueActivitySerializer
from plane.bgtasks import export_task, notification_task
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import (
    EmailNotificationLog,
    ExporterHistory,
    Intake,
    IntakeIssue,
    Issue,
    IssueActivity,
    IssueRelation,
    IssueSubscriber,
    Notification,
    Project,
    State,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

W = "/api/workspaces/northwind/"
EXPAND = "expand=issue_relation,issue_related"
PRIVATE = "a private item"


@pytest.fixture
def project(workspace):
    def make(code):
        project = Project.objects.create(
            name=f"Project {code}", identifier=code, workspace=workspace, network=0, guest_view_all_features=True
        )
        State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
        return project

    return make


@pytest.fixture
def ours(project):
    return project("WEB")


@pytest.fixture
def theirs(project):
    return project("SEC")


@pytest.fixture
def item(ours):
    return Issue.objects.create(name="Login page", project=ours)


@pytest.fixture
def hidden(theirs):
    return Issue.objects.create(name="Salary leak", project=theirs)


@pytest.fixture
def request_in_queue(workspace):
    with changes.change(workspace.owner) as ch:
        department = departments.create(ch, code="IT", name_en="IT")
    department.refresh_from_db()
    return Issue.objects.create(name="New laptop", project=department.queue_project)


@pytest.fixture
def person(make_user):
    def sign_in(name, *projects, role="editor", **kw):
        user = make_user(f"{name}@example.com", display_name=name, **kw)
        for project in projects:
            give(user, role, {"project": project.id})
        client = Client(raise_request_exception=False)
        client.force_login(user)
        client.user = user
        return client

    return sign_in


@pytest.fixture
def sara(person, ours):
    """Can open one side only."""
    return person("sara", ours)


@pytest.fixture
def omar(person, ours, theirs):
    """Can open both."""
    return person("omar", ours, theirs)


@pytest.fixture
def history(monkeypatch):
    """Plane writes it in the background. Here it is written at once."""
    monkeypatch.setattr(issue_activity, "delay", lambda **kw: issue_activity(**{**kw, "notification": False}))


def at(item):
    return f"{W}projects/{item.project_id}/issues/{item.id}/"


def number(item):
    return f"{item.project.identifier}-{item.sequence_id}"


def send(client, method, url, body):
    return client.generic(method, url, json.dumps(body), "application/json")


def relate(client, item, *others, kind="blocked_by"):
    return send(
        client, "POST", f"{at(item)}issue-relation/", {"relation_type": kind, "issues": [str(i) for i in others]}
    )


def unrelate(client, item, other, kind="blocked_by"):
    return send(client, "POST", f"{at(item)}remove-relation/", {"relation_type": kind, "related_issue": str(other)})


def answer(response):
    return response.status_code, response.content


def not_found():
    return answer(not_found_response(RequestFactory().get("/")))


def related(client, item):
    """{address: the names of the items it shows as related} for every address that shows them."""
    project = f"{W}projects/{item.project_id}/"
    by_kind = client.get(f"{at(item)}issue-relation/").json()
    found = {"relations list": [each["name"] for entries in by_kind.values() for each in entries]}
    for name, url, row in (
        ("detail", f"{at(item)}?{EXPAND}", lambda data: data),
        ("by number", f"{W}work-items/{number(item)}/?{EXPAND}", lambda data: data),
        ("chosen items", f"{project}issues/list/?issues={item.id}&{EXPAND}", lambda data: data[0]),
        ("list with details", f"{project}issues-detail/?{EXPAND}", lambda data: data["results"][0]),
    ):
        shown = row(client.get(url).json())
        found[name] = [each["name"] for each in (*shown["issue_relation"], *shown["issue_related"])]
    assert len(found) == 5
    return found


@pytest.mark.parametrize("made_here", [True, False])
def test_only_who_can_open_the_other_item_sees_the_relation(omar, sara, person, ours, item, hidden, made_here):
    ends = (item, hidden) if made_here else (hidden, item)
    IssueRelation.objects.create(issue=ends[0], related_issue=ends[1], relation_type="blocked_by", project=ours)
    assert set(map(tuple, related(omar, item).values())) == {("Salary leak",)}
    for closed in (sara, person("reader", ours, role="reader")):
        assert set(map(tuple, related(closed, item).values())) == {()}


def test_relations_within_a_project_are_shown_to_all_in_it(sara, ours, item):
    other = Issue.objects.create(name="Sign-up page", project=ours)
    assert relate(sara, item, other.id).json()[0]["name"] == "Sign-up page"
    assert set(map(tuple, related(sara, other).values())) == {("Login page",)}
    assert unrelate(sara, item, other.id).status_code == 204


@pytest.mark.parametrize("kind", ["blocked_by", "blocking"])
def test_an_item_the_person_cannot_open_cannot_be_related(sara, omar, ours, item, hidden, request_in_queue, kind):
    other = Issue.objects.create(name="Sign-up page", project=ours)
    for targets in (
        [uuid.uuid4()],
        [hidden.id],
        [request_in_queue.id],
        [other.id, uuid.uuid4()],
        [other.id, hidden.id],
        [other.id, request_in_queue.id],
    ):
        assert answer(relate(sara, item, *targets, kind=kind)) == not_found()
    assert answer(relate(omar, item, hidden.id, request_in_queue.id, kind=kind)) == not_found()
    assert not IssueRelation.objects.exists()
    assert relate(omar, item, hidden.id, other.id, kind=kind).status_code == 201
    assert IssueRelation.objects.count() == 2


def test_a_relation_to_an_item_the_person_cannot_open_cannot_be_removed(sara, omar, item, hidden, request_in_queue):
    relate(omar, item, hidden.id)
    for target in (uuid.uuid4(), hidden.id, request_in_queue.id):
        assert answer(unrelate(sara, item, target)) == not_found()
    assert IssueRelation.objects.count() == 1
    assert unrelate(omar, item, hidden.id).status_code == 204


def test_emergency_access_opens_one_item_and_no_request_in_plane(sara, item, hidden, request_in_queue):
    for lent in (hidden, request_in_queue):
        lend(sara.user, lent.id)
    assert plane_filters.visible_ids([item.id, hidden.id, request_in_queue.id], sara.user) == {item.id, hidden.id}


def named(client, url):
    """(field, old value, new value) of the entries, and everything the answer says."""
    response = client.get(url)
    rows = response.json()
    rows = rows["results"] if isinstance(rows, dict) else rows
    return {(row["field"], row["old_value"], row["new_value"]) for row in rows}, response.content.decode()


def test_the_history_of_an_item_names_the_other_one_only_to_who_can_open_it(
    omar, sara, person, ours, item, hidden, history
):
    number_there, url = number(hidden), f"{at(item)}history/"
    relate(omar, item, hidden.id)
    unrelate(omar, item, hidden.id)
    for address in (url, f"{url}?activity_type=issue-property"):
        assert named(omar, address)[0] == {("blocked_by", "", number_there), ("blocked_by", number_there, "")}
        shown, answered = named(sara, address)
        assert shown == {("blocked_by", "", PRIVATE), ("blocked_by", PRIVATE, "")}
        for trace in (number_there, str(hidden.id), "Salary", "SEC"):
            assert trace not in answered
    assert ("blocked_by", "", "عنصر خاص") in named(person("mona", ours, language="ar"), url)[0]


def test_the_history_names_items_of_the_same_project(sara, ours, item, history):
    """Also after a removed relation, where Plane writes the wrong ID, and after the other item is gone."""
    other = Issue.objects.create(name="Sign-up page", project=ours)
    relate(sara, item, other.id)
    unrelate(sara, item, other.id)
    assert send(sara, "PATCH", at(other), {"parent_id": str(item.id)}).status_code == 204
    expected = {("blocking", "", number(item)), ("blocking", number(item), ""), ("parent", "", number(item))}
    url = f"{at(other)}history/"
    assert named(sara, url)[0] == expected
    item.delete()
    assert named(sara, url)[0] == expected


def test_both_sides_of_a_changed_parent_are_checked(sara, ours, item, hidden):
    other = Issue.objects.create(name="Sign-up page", project=ours)
    IssueActivity.objects.create(
        issue=item,
        project=ours,
        field="parent",
        old_value=number(hidden),
        new_value=number(other),
        old_identifier=hidden.id,
        new_identifier=other.id,
    )
    [entry] = sara.get(f"{at(item)}history/").json()
    assert (entry["old_value"], entry["old_identifier"]) == (PRIVATE, None)
    assert (entry["new_value"], entry["new_identifier"]) == (number(other), str(other.id))


def test_what_a_person_did_names_only_items_the_reader_can_open(omar, sara, item, hidden, history):
    """In the list and in the file made of it. Plane puts an entry about our item under the other project, when the
    relation was made there."""
    relate(omar, item, hidden.id)
    relate(omar, hidden, item.id, kind="relates_to")
    url = f"{W}user-activity/{omar.user.id}/"

    def file(client):
        return send(client, "POST", f"{url}export/", {"date": str(timezone.now().date())}).content.decode()

    ours, theirs = number(item), number(hidden)
    both = {("blocked_by", "", theirs), ("blocking", "", ours), ("relates_to", "", ours), ("relates_to", "", theirs)}
    assert named(omar, url)[0] == both
    assert theirs in file(omar)

    shown, answered = named(sara, url)
    assert shown == {("blocked_by", "", PRIVATE)}
    assert sara.get(url).json()["total_count"] == 1
    assert PRIVATE in file(sara)
    for text in (answered, file(sara)):
        for trace in (theirs, "SEC", "Salary", str(hidden.id)):
            assert trace not in text


def test_the_inbox_and_the_emails_name_only_items_the_receiver_can_open(
    omar, sara, person, ours, theirs, item, hidden, history, monkeypatch
):
    huda = person("huda", ours, theirs)
    every = SimpleNamespace(property_change=True, state_change=True, issue_completed=True, comment=True, mention=True)
    monkeypatch.setattr(notification_task, "_email_choices", lambda user_id: every)
    relate(omar, item, hidden.id)
    for client in (sara, huda):
        IssueSubscriber.objects.create(issue=item, project=ours, subscriber=client.user)
    noor = person("noor", ours)
    mention = f'<mention-component entity_name="user_mention" entity_identifier="{noor.user.id}"></mention-component>'
    entries = IssueActivitySerializer(IssueActivity.objects.filter(issue=item), many=True).data
    notification_task.notifications(
        type="issue_relation.activity.created",
        issue_id=str(item.id),
        project_id=str(ours.id),
        actor_id=str(omar.user.id),
        subscriber=False,
        issue_activities_created=json.dumps(entries, cls=DjangoJSONEncoder),
        requested_data=json.dumps({"description_html": mention}),
        current_instance=json.dumps({"description_html": ""}),
    )

    rows = [*Notification.objects.all(), *EmailNotificationLog.objects.all()]
    assert {(type(row), row.receiver_id) for row in rows} >= {
        (kind, client.user.id) for kind in (Notification, EmailNotificationLog) for client in (sara, huda)
    } | {(Notification, noor.user.id)}
    for row in rows:
        told = row.data["issue_activity"]
        is_open = row.receiver_id == huda.user.id
        assert told["new_value"] == (number(hidden) if is_open else PRIVATE), told["field"]
        assert told["old_value"] in ("", "None")
        whole = json.dumps(row.data)
        assert is_open or (number(hidden) not in whole and str(hidden.id) not in whole)


def test_a_notice_from_before_names_no_item_that_is_closed_now(sara, ours, item, hidden):
    entry = {"id": str(uuid.uuid4()), "field": "parent", "old_value": "None", "new_value": number(hidden)}
    notice = Notification.objects.create(
        workspace=ours.workspace,
        project=ours,
        receiver=sara.user,
        entity_identifier=item.id,
        entity_name="issue",
        title="x",
        data={"issue": {"id": str(item.id)}, "issue_activity": {**entry, "new_identifier": str(hidden.id)}},
    )
    url = f"{W}users/notifications/"
    for answer in (sara.get(url), sara.get(f"{url}?per_page=10&cursor=10:0:0"), sara.post(f"{url}{notice.id}/read/")):
        assert answer.status_code == 200, answer.content
        assert PRIVATE in answer.content.decode()
        assert number(hidden) not in answer.content.decode() and str(hidden.id) not in answer.content.decode()
    Issue.objects.filter(id=hidden.id).update(project=ours)
    assert number(hidden) in sara.get(url).content.decode()


def test_the_export_names_only_items_the_person_can_open(sara, omar, ours, theirs, item, hidden, monkeypatch):
    IssueRelation.objects.create(issue=item, related_issue=hidden, relation_type="blocked_by", project=ours)
    IssueRelation.objects.create(issue=hidden, related_issue=item, relation_type="relates_to", project=theirs)
    Issue.objects.filter(id=item.id).update(parent=hidden)
    made = []
    monkeypatch.setattr(export_task, "upload_to_s3", lambda file, *rest: made.append(file.read()))

    def export(client):
        asked = ExporterHistory.objects.create(
            workspace=ours.workspace, project=[ours.id], provider="json", initiated_by=client.user
        )
        export_task.issue_export_task("json", ours.workspace_id, [str(ours.id)], asked.token, False, "northwind")
        archive = zipfile.ZipFile(io.BytesIO(made.pop()))
        return archive.read(archive.namelist()[0]).decode()

    opened, closed = export(omar), export(sara)
    assert opened.count(number(hidden)) == 3 and PRIVATE not in opened
    assert closed.count(PRIVATE) == 3 and "SEC" not in closed


@pytest.mark.parametrize("field", ["parent", "parent_id"])
def test_a_parent_the_person_cannot_open_is_refused_like_an_unknown_one(
    sara, ours, item, hidden, request_in_queue, field
):
    def answers(id):
        for method, url, body in (
            ("PATCH", at(item), {}),
            ("POST", f"{W}projects/{ours.id}/issues/", {"name": "New"}),
            ("POST", f"{W}draft-issues/", {"name": "New", "project_id": str(ours.id)}),
        ):
            response = send(sara, method, url, {**body, field: str(id)})
            assert response.status_code == 400
            yield response.content.decode().replace(str(id), "ID")

    unknown = list(answers(uuid.uuid4()))
    assert list(answers(hidden.id)) == unknown
    assert list(answers(request_in_queue.id)) == unknown


def test_so_is_an_item_that_an_intake_item_is_said_to_repeat(person, ours, item, hidden, request_in_queue):
    intake = Intake.objects.create(name="Intake", is_default=True, project=ours)
    IntakeIssue.objects.create(intake=intake, issue=item, project=ours)
    manager = person("mona", ours, role="manager")

    def refusal(id):
        url = f"{W}projects/{ours.id}/inbox-issues/{item.id}/"
        response = send(manager, "PATCH", url, {"status": 2, "duplicate_to": str(id)})
        assert response.status_code == 400
        return response.content.decode().replace(str(id), "ID")

    assert refusal(uuid.uuid4()) == refusal(hidden.id) == refusal(request_in_queue.id)


@pytest.mark.parametrize("choosing", ["issue_relation", "parent", "sub_issue"])
def test_the_search_for_an_item_to_connect_does_not_tell_that_another_exists(
    sara, omar, ours, item, hidden, request_in_queue, choosing
):
    relate(omar, hidden, item.id)

    def found(id):
        response = sara.get(f"{W}projects/{ours.id}/search-issues/?search=page&{choosing}=true&issue_id={id}")
        return response.status_code, [each["name"] for each in response.json()]

    assert found(uuid.uuid4()) == found(hidden.id) == found(request_in_queue.id) == (200, ["Login page"])
    assert found(item.id) == (200, [])


def test_a_longer_list_asks_about_access_no_more_often(omar, ours, theirs):
    def asked(items):
        ids = ",".join(str(item.id) for item in items)
        counts = []
        for path in ("issues-detail/?", f"issues/list/?issues={ids}&"):
            with CaptureQueriesContext(connection) as queries:
                assert omar.get(f"{W}projects/{ours.id}/{path}{EXPAND}").status_code == 200
            counts.append(sum("pz_org" in query["sql"] for query in queries))
        return counts

    def add():
        item = Issue.objects.create(name="Ours", project=ours)
        for _ in range(2):
            other = Issue.objects.create(name="Theirs", project=theirs)
            IssueRelation.objects.create(issue=item, related_issue=other, relation_type="blocked_by", project=ours)
        return item

    items = [add()]
    few = asked(items)
    items += [add() for _ in range(4)]
    assert asked(items) == few
    assert all(few)
