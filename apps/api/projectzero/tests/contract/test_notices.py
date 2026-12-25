# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import email_rules, hooks, jobs, notify
from projectzero.core.job_models import Job
from projectzero.core.notify_models import NotifyPref
from projectzero.tests.unit.test_mail import relay, run_jobs_now  # noqa: F401
from plane.db.models import (
    EmailNotificationLog,
    Issue,
    IssueAssignee,
    Notification,
    Project,
    State,
    UserNotificationPreference,
    WorkspaceMember,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("notifications")]

INBOX = "/api/workspaces/northwind/users/notifications/"
PAGE = "?per_page=300&cursor=300:0:0"
PREFERENCES = "/api/pz/me/notification-preferences/"


@pytest.fixture(autouse=True)
def kinds(monkeypatch):
    monkeypatch.setattr(notify, "KINDS", {})
    notify.register_kind("place.news", about_item=False)
    notify.register_kind("place.act", about_item=False, needs_action=True)
    notify.register_kind("item.news")
    notify.register_kind("item.act", needs_action=True)
    notify.register_kind("ours.asked", about_item=False, label_key="request_notices.approved_kind")
    monkeypatch.setattr(email_rules, "ITEM_FIELDS", {"item.comment": "comment"})
    monkeypatch.setattr(email_rules, "GROUPS", {"items": ("item",), "access": ("place", "ours")})
    monkeypatch.setattr(email_rules, "label", lambda kind, locale=None: f"About {kind}")


@pytest.fixture(autouse=True)
def may_open(monkeypatch):
    """The IDs of those who may open every item. None if nobody answers the question."""
    allowed = set()
    monkeypatch.setattr(hooks, "_hooks", {"can_open": lambda user_id, item_id: user_id in allowed})
    return allowed


@pytest.fixture
def person(make_user, workspace):
    def make(name, **kw):
        user = make_user(f"{name}@example.com", first_name=name, **kw)
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
        user.client = Client()
        user.client.force_login(user)
        return user

    return make


@pytest.fixture
def sara(person):
    return person("sara")


@pytest.fixture
def item(workspace):
    return make_item(workspace)


def make_item(workspace, identifier="WEB"):
    project = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, network=0)
    state = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    return Issue.objects.create(name="New laptop", project=project, workspace=workspace, state=state)


def tell(kind, *people, name="Omar", project="Website", **about):
    texts = {"title_key": "emails.added_title", "text_key": "emails.added_body"}
    notify.send(kind, [one.id for one in people], **texts, params={"name": name, "project": project}, **about)


def inbox(user, query=PAGE):
    data = user.client.get(INBOX + query).json()
    return data["results"] if isinstance(data, dict) else data


def switch(user, kind, in_app=True, email=True):
    body = {"results": [{"kind": kind, "in_app": in_app, "email": email}]}
    return user.client.put(PREFERENCES, json.dumps(body), "application/json")


def waiting():
    return Job.objects.filter(kind="core.email", state="queued")


def test_a_notice_reaches_planes_inbox_in_the_readers_language(sara, person):
    lina = person("lina", language="ar")
    department = uuid.uuid4()
    opens = {"type": "settings", "tab": "members"}
    tell("place.news", sara, lina, place={"department": department}, open=opens)

    row = Notification.objects.get(receiver=sara)
    assert (row.entity_name, row.entity_identifier, row.project_id) == ("pz", department, None)
    [shown] = inbox(sara)
    title = "You are now in Website"
    text = "Omar added you to the project Website. You can open it now."
    assert shown["data"]["pz"] == {"kind": "place.news", "title": title, "text": text, "open": opens}
    assert (shown["id"], shown["title"], shown["is_mentioned_notification"]) == (str(row.id), title, False)
    assert inbox(lina)[0]["data"]["pz"]["title"] == "تمت إضافتك إلى Website"


def test_planes_list_count_and_marks_work_for_both_sorts_of_notice(sara, item):
    plane = {"workspace": item.workspace, "receiver": sara, "entity_name": "issue", "entity_identifier": item.id}
    Notification.objects.create(title="Plane's", sender="in_app:issue_activities:subscribed", **plane)
    Notification.objects.create(title="Mention", sender="in_app:issue_activities:mentioned", **plane)
    tell("place.news", sara, project="One")
    tell("place.news", sara, project="Two")
    ours, oldest = "You are now in Two", "Plane's"

    def titles(query):
        return [row["title"] for row in inbox(sara, query)]

    def agree():
        unread = sara.client.get(INBOX + "unread/").json()["total_unread_notifications_count"]
        return unread == len(titles(PAGE + "&read=false"))

    for query in ("", PAGE):
        assert titles(query) == [ours, "You are now in One", oldest]
    assert agree()
    assert titles(PAGE + "&mentioned=true") == ["Mention"]
    assert titles(PAGE + "&type=assigned") == []
    assert titles("?per_page=1&cursor=1:1:0") == ["You are now in One"]

    address = f"{INBOX}{Notification.objects.get(title=ours).id}/"
    assert sara.client.post(address + "read/").json()["data"]["pz"]["title"] == ours
    assert titles(PAGE + "&read=true") == [ours]
    assert len(titles(PAGE + "&read=false")) == 2 and agree()
    later = json.dumps({"snoozed_till": (timezone.now() + timedelta(days=1)).isoformat()})
    sara.client.patch(address, later, "application/json")
    assert titles(PAGE + "&snoozed=true") == [ours]
    sara.client.post(address + "archive/")
    assert titles(PAGE + "&archived=true") == [ours]
    assert titles(PAGE) == ["You are now in One", oldest] and agree()
    sara.client.post(INBOX + "mark-all-read/")
    assert titles(PAGE + "&read=false") == [] and agree()


def test_the_inbox_can_show_only_requests(sara, item):
    """The filter "Requests and approvals", and "Mark all as read" while it is on."""
    plane = {"workspace": item.workspace, "receiver": sara, "entity_name": "issue", "entity_identifier": item.id}
    Notification.objects.create(title="Plane's", sender="in_app:issue_activities:subscribed", **plane)
    tell("place.news", sara, project="One")
    tell("ours.asked", sara, project="Two")
    tell("ours.asked", sara, project="Three")
    IssueAssignee.objects.create(issue=item, project=item.project, workspace=item.workspace, assignee=sara)
    requests, all = ["You are now in Three", "You are now in Two"], 4

    def titles(query):
        return [row["title"] for row in inbox(sara, query)]

    for query in ("?", PAGE + "&"):
        assert titles(query + "type=requests") == requests
        assert titles(query + "type=assigned,requests") == [*requests, "Plane's"]
        assert titles(query + "type=assigned") == ["Plane's"]
        assert len(titles(query + "type=all")) == all
    assert titles(PAGE + "&type=requests&mentioned=true") == []

    sara.client.post(INBOX + "mark-all-read/", {"type": "requests", "archived": True}, "application/json")
    assert len(titles(PAGE + "&read=false")) == all, "the archived ones, and there are none"
    marked = sara.client.post(INBOX + "mark-all-read/", {"type": "requests"}, "application/json")
    assert marked.status_code == 200
    assert titles(PAGE + "&read=false") == ["You are now in One", "Plane's"]


def test_a_notice_that_asks_for_something_stays_unread_until_it_is_done(sara):
    """Whatever the way it was done or ended: the kind says what still waits. The list and the count both ask."""
    waiting = set()
    notify.register_kind("place.asks", about_item=False, needs_action=True, waits=lambda user_id, ids: ids & waiting)
    one, two, team = (uuid.uuid4() for _ in range(3))
    tell("place.asks", sara, project="One", place={"department": one})
    tell("place.asks", sara, project="Two", place={"department": two})
    tell("place.asks", sara, project="Team", place={"department": two}, open={"type": "team", "id": str(team)})
    tell("place.asks", sara, project="Unknown", place={"department": one}, until_done=False)
    tell("place.news", sara, project="News")
    waiting.update({str(one), str(team)})

    def unread(query=PAGE + "&read=false"):
        return sorted(row["title"].removeprefix("You are now in ") for row in inbox(sara, query))

    def counted():
        return sara.client.get(INBOX + "unread/").json()["total_unread_notifications_count"]

    flags = {row["title"]: row["data"]["pz"].get("until_done") for row in inbox(sara)}
    assert list(flags.values()) == [None, None, True, True, True]
    assert (counted(), unread()) == (4, ["News", "One", "Team", "Unknown"])
    waiting.discard(str(one))
    assert unread("?read=false") == unread() == ["News", "Team", "Unknown"]
    waiting.clear()
    assert (counted(), unread()) == (2, ["News", "Unknown"])
    asks = Notification.objects.get(title="You are now in One")
    assert sara.client.delete(f"{INBOX}{asks.id}/read/").status_code == 200
    assert unread() == ["News", "Unknown"], "it is done, so it is read again"


def test_only_the_receiver_sees_it(sara, person, make_user):
    tell("place.news", sara)
    assert inbox(person("omar")) == inbox(person("lina"), "") == []
    stranger = Client()
    stranger.force_login(make_user("stranger@example.com"))
    assert stranger.get(INBOX).status_code == 403
    assert Client().get(INBOX).status_code == 401


@pytest.mark.feature("notifications")
def test_a_kind_can_be_switched_off(sara, person):
    omar = person("omar")
    assert switch(sara, "place.news", in_app=False, email=False).status_code == 200
    assert switch(omar, "place.news", email=False).status_code == 200
    tell("place.news", sara, omar)
    assert not waiting().exists()
    assert [row.receiver_id for row in Notification.objects.all()] == [omar.id]

    switch(sara, "place.news", in_app=False)
    tell("place.news", sara)
    assert inbox(sara) == [] and waiting().count() == 1


@pytest.mark.feature("notifications")
def test_a_kind_that_needs_action_always_is_in_the_inbox(sara):
    both = [{"kind": kind, "in_app": False} for kind in ("place.news", "place.act")]
    response = sara.client.put(PREFERENCES, json.dumps({"results": both}), "application/json")
    assert (response.status_code, response.json()["code"]) == (422, "notice_needs_action")
    assert response.json()["details"] == {"kind": "place.act"}
    assert not NotifyPref.objects.exists(), "all of it is saved or nothing"

    NotifyPref.objects.create(user=sara, kind="place.act", in_app=False, email=False)
    tell("place.act", sara)
    assert len(inbox(sara)) == waiting().count() == 1


@pytest.mark.feature("notifications")
def test_the_switches_are_the_persons_own(sara, person):
    omar = person("omar")
    for user in (sara, omar):
        UserNotificationPreference.objects.get_or_create(user=user)
    assert switch(sara, "item.news", email=False).status_code == 200
    assert switch(sara, "item.comment", in_app=None, email=False).status_code == 200
    saved = sara.client.get(PREFERENCES).json()
    rows = {row["kind"]: (row["in_app"], row["email"], row["email_state"]) for row in saved["results"]}
    assert rows == {
        "item.comment": (None, False, "optional"),
        "item.news": (True, False, "optional"),
        "item.act": (None, True, "required"),
        "place.news": (True, True, "optional"),
        "place.act": (None, True, "required"),
        "ours.asked": (True, True, "optional"),
    }
    assert saved["results"][0]["group"] == {"key": "items", "label": "Work items and projects"}
    assert sara.client.put(PREFERENCES, json.dumps(saved), "application/json").json() == saved
    others = {row["kind"]: row["email"] for row in omar.client.get(PREFERENCES).json()["results"]}
    assert others["item.news"] and others["item.comment"]
    assert Client().get(PREFERENCES).status_code == 401
    unknown = switch(sara, "no.such.kind")
    assert (unknown.status_code, unknown.json()["code"]) == (422, "unknown_kind")


def test_updates_about_one_item_are_one_email_after_five_minutes(sara, item, may_open, relay):  # noqa: F811
    may_open.add(sara.id)
    tell("item.news", sara, item_id=item.id, open={"type": "work_item"}, name="Omar")
    tell("item.news", sara, item_id=item.id, open={"type": "work_item"}, name="Lina")
    assert len(inbox(sara)) == 2
    wait = waiting().get().run_at - timezone.now()
    assert timedelta(minutes=4) < wait <= timedelta(minutes=5)
    jobs.run_due()
    assert relay.sent == []

    run_jobs_now()
    [(_, recipients, message)] = relay.sent
    text = message.get_body(("plain",)).get_content()
    assert (recipients, message["Subject"]) == (["sara@example.com"], "You are now in Website")
    assert text.count("You are now in Website") == 1
    assert "Omar added you" in text and "Lina added you" in text
    assert f"http://localhost:3000/northwind/projects/{item.project_id}/issues/{item.id}/" in text


def test_different_notices_in_one_email_keep_their_titles(sara, relay):  # noqa: F811
    tell("place.news", sara, project="<b>One</b>")
    tell("place.news", sara, project="Two")
    run_jobs_now()
    [(_, _, message)] = relay.sent
    lines = [line.strip() for line in message.get_body(("plain",)).get_content().splitlines() if line.strip()]
    assert message["Subject"] == "You are now in Two"
    start = lines.index("You are now in <b>One</b>")
    assert lines[start + 1].startswith("Omar added you to the project <b>One</b>.")
    assert lines[start + 2] == "You are now in Two"
    assert "http://localhost:3000/northwind/notifications/" in lines


def test_a_notice_that_needs_action_is_emailed_at_once(sara, item, may_open, relay):  # noqa: F811
    may_open.add(sara.id)
    tell("item.news", sara, item_id=item.id)
    tell("item.act", sara, item_id=item.id)
    jobs.run_due()
    assert len(relay.sent) == 1


@pytest.mark.feature("access")
def test_an_item_notice_goes_only_to_those_who_may_open_it(sara, person, item, may_open, monkeypatch):
    omar = person("omar")
    may_open.add(sara.id)
    for kind in ("item.news", "item.act"):
        tell(kind, sara, omar, item_id=item.id)
    assert {row.receiver_id for row in Notification.objects.all()} == {sara.id}
    assert {job.payload["to"] for job in waiting()} == {sara.email}

    Notification.objects.all().delete()
    waiting().delete()
    monkeypatch.setattr(hooks, "_hooks", {})
    tell("item.act", sara, omar, item_id=item.id)
    assert not Notification.objects.exists() and not waiting().exists()


def test_the_kind_says_whether_there_is_an_item_to_check(sara, item):
    with pytest.raises(ValueError):
        tell("place.news", sara, item_id=item.id)
    with pytest.raises(ValueError):
        tell("item.news", sara)
    with pytest.raises(ValueError):
        notify.register_kind("item.news")


@pytest.mark.feature("access")
def test_the_email_is_dropped_when_access_ends_before_it_is_sent(sara, person, item, may_open, relay):  # noqa: F811
    omar = person("omar")
    may_open.update({sara.id, omar.id})
    tell("item.news", sara, omar, item_id=item.id)
    tell("place.news", sara)
    may_open.remove(sara.id)
    sara.is_active = False
    sara.save()
    run_jobs_now()
    assert [recipients for _, recipients, _ in relay.sent] == [[omar.email]]
    assert not waiting().exists()


@pytest.mark.feature("access")
def test_forget_removes_what_a_person_was_told(sara, person, item, may_open):
    omar = person("omar")
    other = make_item(item.workspace, "OPS")
    may_open.update({sara.id, omar.id})
    project, department = {"project": item.project_id}, {"department": uuid.uuid4()}
    for kind, about in {"item.news": {"item_id": item.id}, "place.news": {"place": project}}.items():
        tell(kind, sara, omar, **about)
    tell("item.news", sara, item_id=other.id)
    tell("place.news", sara, place=department)
    # Plane's own notice and email name the item too.
    about = {"entity_name": "issue", "entity_identifier": item.id, "receiver": sara}
    Notification.objects.create(title="x", sender="x", workspace=item.workspace, project=item.project, **about)
    EmailNotificationLog.objects.create(triggered_by=omar, entity="issue", **about)

    def left(user):
        about = Notification.all_objects.filter(receiver=user).values_list("entity_identifier", flat=True)
        emails = waiting().filter(payload__to=user.email)
        return sorted(map(str, about)), sorted(job.payload["context"]["item"] or "" for job in emails)

    notify.forget(sara.id, place=project)
    assert left(sara) == (sorted([str(other.id), str(department["department"])]), ["", str(other.id)])
    assert not EmailNotificationLog.all_objects.exists()
    notify.forget(sara.id, place=department)
    notify.forget(str(sara.id), item_id=str(other.id))
    assert left(sara) == ([], [])
    assert left(omar) == (sorted([str(item.id), str(item.project_id)]), ["", str(item.id)])
    with pytest.raises(ValueError):
        notify.forget(omar.id)
