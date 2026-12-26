# SPDX-License-Identifier: AGPL-3.0-only

"""A marker cannot show that a total is wrong. So every answer is compared with the answer the same person would get
if the project or the queue they cannot open did not exist. Any difference tells them something: a count, an ID, a
status."""

import json
import re
from collections import defaultdict
from functools import partial

import pytest
from django.test import RequestFactory

from projectzero.core.errors import not_found_response
from projectzero.org import changes, emergency
from projectzero.org.access import read
from projectzero.org.gate.disabled import W
from projectzero.org.models import Department
from projectzero.req.content.comments import PRIVATE
from projectzero.req.models import Request, Status
from projectzero.tests.canary.allow import ALLOW, KNOWN
from projectzero.tests.canary.calls import COUNT_ROUTES, ORG_ADMIN_ROUTES
from plane.db.models import IssueComment, Notification, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]


UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
# A copy, whose every part gets an ID and an address of its own, and a sum that nobody has got before.
NEW_EACH_TIME = {
    "POST api/pz/forms/<uuid:form_id>/copy/": rf"{UUID}|(?<=/f/)[^/\"]+",
    "POST api/pz/request-types/<uuid:type_id>/copy/": UUID,
    "GET api/pz/f/<str:form_key>/challenge/": r'(?<=":")[^"]+',
}
TIME = r'"\d{4}-\d\d-\d\dT[^"]*"'


def steady(body, call=None):
    """The answer without times, the signatures of links to files, which hold the time too, and the ID of what the call
    itself has made: a settings row that Plane makes when it is first read, a comment, a draft, a folder, time on an
    item, the work that a schedule was told to make now. Since when the jobs have waited is told only once they have
    waited for some minutes. A team's invite link is new each time."""
    body = re.sub(r'X-Amz-[^"]*', "", re.sub(TIME, '"time"', body))
    body = re.sub(r'/join/[\w-]+"', '/join/new"', body)
    body = body.replace('"waiting_since":"time"', '"waiting_since":null')
    # A private dashboard copy and each of its widgets receive fresh IDs on every request.
    if '"name":{"en":"Canary copy"' in body and '"cards":[' in body:
        body = re.sub(r'"id":"[0-9a-f-]{36}"(?=,"(?:name|kind)":)', '"id":"new"', body)
    if '"name_en":"x","name_ar":"","is_milestone":false' in body:
        body = re.sub(r'"id":"[0-9a-f-]{36}"(?=,"name_en")', '"id":"new"', body)
    # A follow-up gets a fresh ID on each rolled-back creation. Keep its project and number in the comparison.
    body = re.sub(
        r'"converted":true,"task":{"id":"[0-9a-f-]{36}"(?=,"ref":)', '"converted":true,"task":{"id":"new"', body
    )
    made = (
        r'"id":"[0-9a-f-]{36}"(?=,"(created_at":"time"|comment_html"|number"|name":{"en":"(?:x|root folder)"|item_id"))'
    )
    if call and re.fullmatch(r"POST api/pz/automation/(flows/|connections/|.*/(test|run|again)/)", call.name):
        # A new flow or connection, or a new run of the flow in the address.
        body = re.sub(r'^\{"id":"[0-9a-f-]{36}"(?=,"(?:name|flow|kind)":)', '{"id":"new"', body)
    if call and call.name == "POST api/pz/template-schedules/<uuid:schedule_id>/run-now/":
        # Only the new occurrence and its root have random IDs. Compare the state and every pre-existing ID.
        body = re.sub(r'"last_root_id":"[0-9a-f-]{36}"', '"last_root_id":"new"', body)
        body = re.sub(r'"last_run":\{"id":"[0-9a-f-]{36}"', '"last_run":{"id":"new"', body)
    if call and call.name == "POST api/pz/requests/<uuid:request_id>/files/":
        # A new file, with a new place in the storage.
        body = re.sub(r'"id":"[0-9a-f-]{36}"(?=,"name":"x.pdf")|"key":"[^"]*"', '"id":"new"', body)
    if call and call.name == "GET api/pz/settings/server/":
        # The free memory and disk of the machine change from one moment to the next. Everything else is compared.
        body = re.sub(r'("(?:memory|disk)":\{"total":\d+,"(?:available|free)":)\d+', r"\g<1>0", body)
    if call and call.name in NEW_EACH_TIME:
        body = re.sub(NEW_EACH_TIME[call.name], "new", body)
    if call and call.name == "POST api/pz/setup/example/":
        # A new project and a new dashboard of the person's own.
        body = re.sub(r'"(project|dashboard)":"[0-9a-f-]{36}"', r'"\1":"new"', body)
    return re.sub(made, '"id":"new"', body)


@pytest.mark.feature("templates")
def test_repeating_a_task_never_exposes_a_hidden_project_or_unrelated_request(canary, ask_all):
    """Repeat these two writes even when the larger sweep is skipped. Only compare an occurrence that actually ran."""

    def schedules(person, call):
        return call.route.startswith("api/pz/template-schedules/") and call.route.endswith(("/run-now/", "/preview/"))

    people = ["member", "emergency_access"]
    before = ask_all(people, only=schedules)
    without_draft = ask_all(people, change=partial(_remove_request, canary.ids["q"].request_draft), only=schedules)
    hidden = ask_all(["emergency_access"], change=partial(_remove_project, canary.ids["a"].project), only=schedules)
    runs = [key for key in before if key[0] == "member" and key[1].route.endswith("/run-now/")]
    assert len(runs) == 1 and before[runs[0]].status == 200
    original = json.loads(before[runs[0]].body)
    repeated = json.loads(without_draft[runs[0]].body)
    assert original["last_run"]["id"] != repeated["last_run"]["id"]
    assert original["last_run"]["state"] == repeated["last_run"]["state"] == "done"
    for batch in (without_draft, hidden):
        for key, changed in batch.items():
            current = before[key]
            assert (current.status, steady(current.body, key[1])) == (changed.status, steady(changed.body, key[1]))


def _remove_project(project):
    """As if it did not exist, or as if the department whose queue it is had none."""
    Request.objects.system("test").filter(department__queue_project=project).delete()
    Status.objects.filter(department__queue_project=project).delete()
    with changes.automatic():
        Department.objects.filter(queue_project=project).update(queue_project=None)
    Project.all_objects.filter(pk=project).delete()


def _remove_request(request_id):
    Request.objects.system("test").get(pk=request_id).issue.delete(soft=False)


def _remove_private_note(request_id):
    """With what people were told of it."""
    assert IssueComment.objects.filter(issue=request_id, access=PRIVATE).delete() == 1
    Notification.objects.filter(entity_identifier=request_id, title__contains="private note").delete()


@pytest.fixture(scope="module")
def ask_without(clients, ask_all, answers):
    """`ask_without(key, change)`: what those get who may not see `key`, after `change` has removed it. Left out are the
    calls that they get the general "not found" from. It is what they get for a thing that does not exist."""
    body = not_found_response(RequestFactory().get("/")).content.decode()

    def ask(key, change, only=lambda call: True):
        return ask_all(
            [person for person in clients if person not in ALLOW[key]],
            change,
            lambda person, call: only(call) and answers[person, call][:2] != (404, body),
        )

    return ask


@pytest.fixture(scope="module")
def without(canary, ask_without):
    """Answers without project A, and without the queue."""
    return [ask_without(f"item_{side}", partial(_remove_project, canary.ids[side].project)) for side in ("a", "q")]


@pytest.fixture(scope="module")
def without_draft(canary, ask_without):
    """Our answers without the request that is still being written."""
    return ask_without(
        "request_draft",
        partial(_remove_request, canary.ids["q"].request_draft),
        # A new grant has another ID each time.
        lambda call: call.route.startswith("api/pz/") and call.name != "POST api/pz/grants/",
    )


@pytest.fixture(scope="module")
def without_private_notes(canary, ask_without):
    """Our answers about requests, and Plane's about notices, without the note of each request that has one."""
    ids = canary.ids["q"]
    notes = {
        "private_note": ids.request,
        "note_on_request_by_resolver": ids.request_by_resolver,
        "note_on_request_waiting": ids.request_waiting,
    }

    def about_requests(call):
        return call.route.startswith(("api/pz/requests/", "api/pz/me/")) or "/notifications/" in call.route

    return [ask_without(key, partial(_remove_private_note, id), about_requests) for key, id in notes.items()]


def _check_calendar_without_queue(canary, person, before, after):
    # The queue is private, but the one request taken in _requests() is on its resolver's calendar.
    assert before.status == after.status == 200
    # This is a read. steady() normalizes the ID of newly created records with a number.
    original = json.loads(before.body)
    if person == "resolver":
        [row] = original["requests"]
        ids = canary.ids["q"]
        assert (row["id"], row["number"]) == (ids.request, ids.request_number)
        assert canary.markers[row["title"]] == "request_open"
        assert set(row) == {"id", "number", "title", "start_date", "target_date", "opened_at"}
    else:
        assert original["requests"] == []
    assert json.loads(after.body) == original | {"requests": []}


def _automation_without_queue(canary, person, call, before, after):
    if person not in ALLOW["rule_q"] or call.method != "GET":
        return False
    ids = canary.ids["q"]
    options = f"/api/pz/automation/options/?department={ids.department}"
    history = f"/api/pz/automation/rules/{ids.department_rule}/runs/"
    if call.url not in (options, history):
        return False
    assert before.status == after.status == 200
    original, current = json.loads(before.body), json.loads(after.body)
    if call.url == options:
        assert original["states"]
        assert current == original | {"states": []}
    else:
        [run] = original["results"]
        assert run["item"] == {"id": ids.request, "ref": ids.request_number}
        assert current == original | {"results": [run | {"item": None}]}
    return True


def _check_removed_dependency(canary, before, after):
    # B belongs to the reader. Its sole predecessor A is represented by a direction, never by its ID or schedule.
    item = str(canary.item_b.pk)
    assert before.status == after.status == 200
    own = {"visible": [item], "writable": [item], "edges": []}
    assert json.loads(after.body) == own
    assert json.loads(before.body) == own | {"edges": [{"from": None, "to": item, "type": "FS", "delay": 0}]}


def test_no_answer_depends_on_a_project_the_person_cannot_open(canary, answers, without):
    different = defaultdict(list)
    for removed, found in zip(("a", "q"), without, strict=True):
        for (person, call), answer in found.items():
            before = answers[person, call]
            if removed == "q" and call.route == "api/pz/meetings/assigned/" and before.status == 200:
                _check_calendar_without_queue(canary, person, before, answer)
            elif removed == "q" and _automation_without_queue(canary, person, call, before, answer):
                continue
            elif (
                removed == "a"
                and person == "emergency_access"
                and call.method == "DELETE"
                and call.url == f"/api/pz/items/{emergency.number_of(canary.item_a)}/emergency-access/"
            ):
                # Only an existing personal grant can be ended. No item data accompanies the acknowledgement.
                assert (before.status, before.body) == (204, "")
                missing = not_found_response(RequestFactory().get("/")).content.decode()
                assert (answer.status, answer.body) == (404, missing)
            elif (
                removed == "a"
                and person == "member_of_another_project"
                and call.name == "POST api/pz/timeline/"
                and str(canary.item_b.pk) in json.loads(call.body)["ids"]
            ):
                _check_removed_dependency(canary, before, answer)
            elif (before.status, steady(before.body, call)) != (answer.status, steady(answer.body, call)):
                different[person, call.name].append((call.url, before.body[:300], answer.body[:300]))
    new = {
        (person, name): examples
        for (person, name), examples in different.items()
        if not {(person, name), ("*", name)} & {*KNOWN, *COUNT_ROUTES}
    }
    assert new == {}
    places = {*different, *(("*", name) for _, name in different)}
    assert set(COUNT_ROUTES) - places == set(), "No longer needed: remove these from COUNT_ROUTES in calls.py"


@pytest.mark.feature("portal")
def test_nobody_can_tell_that_a_request_is_being_written(answers, without_draft):
    """Not even those who will read it once it is sent."""
    different = {
        (person, call.name)
        for (person, call), answer in without_draft.items()
        if (answer.status, steady(answer.body, call))
        != (answers[person, call].status, steady(answers[person, call].body, call))
    }
    assert different == set()


@pytest.mark.feature("queue")
@pytest.mark.parametrize("person,scope", [("requester", "types"), ("member_of_both_projects", "projects")])
def test_my_permissions_are_stable_when_the_database_returns_grants_in_a_different_order(
    person, scope, clients, monkeypatch
):
    """A query plan change after removing a private note must not alter the bytes of the permissions response."""
    grants = read.live_grants
    client = clients[person]
    monkeypatch.setattr(read, "live_grants", lambda: grants().order_by("id"))
    first = client.get("/api/pz/me/")
    monkeypatch.setattr(read, "live_grants", lambda: grants().order_by("-id"))
    second = client.get("/api/pz/me/")
    assert first.status_code == second.status_code == 200
    assert len(first.json()["permissions"][scope]) >= 2
    assert first.json() == second.json()
    assert first.content == second.content


@pytest.mark.feature("queue")
def test_nobody_can_tell_that_there_is_a_private_note(answers, without_private_notes):
    """Neither the requester nor an approver, also when they resolve or manage such requests."""
    different = {
        (person, call.name)
        for (person, call), answer in (pair for found in without_private_notes for pair in found.items())
        if (answer.status, steady(answer.body, call))
        != (answers[person, call].status, steady(answers[person, call].body, call))
    }
    assert different == set()


def without_texts(value):
    """Every number in an answer, and how many entries each list has."""
    if isinstance(value, dict):
        return {key: without_texts(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [without_texts(inner) for inner in value]
    return "text" if isinstance(value, str) else value


@pytest.mark.feature("access")
def test_an_org_admin_counts_no_more_than_anyone_else(calls, answers):
    """Outside our own addresses, where they manage people and access, they are an employee like any other. They may
    also create a project."""

    def totals(person, call):
        answer = answers[person, call]
        is_json = "application/json" in answer.headers and answer.body
        return answer.status, without_texts(json.loads(answer.body)) if is_json else answer.body

    create = "POST api/workspaces/<str:slug>/projects/"
    planes = [call for call in calls if not call.route.startswith("api/pz/") and call.name != create]
    different = {
        call.name for call in planes if totals("org_admin_no_other_grant", call) != totals("unrelated_employee", call)
    }
    assert different == set(ORG_ADMIN_ROUTES)
    assert any(totals("member", call) != totals("unrelated_employee", call) for call in planes)


@pytest.mark.feature("views")
def test_project_analytics_counts_only_views_the_person_can_see(canary, calls, answers):
    ids = canary.ids["a"]
    [chart] = [
        call
        for call in calls
        if call.name == f"GET {W}advance-analytics-charts/"
        and call.url.endswith(f"?type=projects&project_ids={ids.project}")
    ]
    people = ALLOW["item_a"] | {"in_audience_not_in_project"}
    for person in people:
        answer = answers[person, chart]
        assert answer.status == 200, (person, answer.body)
        [views] = [row for row in json.loads(answer.body) if row["key"] == "views"]
        expected = (person in ALLOW["item_a"]) + sum(person in ALLOW[key] for key in ids.saved_views)
        assert views["count"] == expected, person


@pytest.mark.feature("dashboards")
def test_the_canary_dashboard_card_counts_only_what_each_person_may_open(calls, answers, without):
    """Every persona computes the canary dashboard card, and no hidden project changes its numbers."""
    card_route = "POST api/pz/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/"
    card_calls = [call for call in calls if call.name == card_route]
    assert card_calls
    different = [
        (person, call.url)
        for found in without
        for (person, call), answer in found.items()
        if call.name == card_route
        and (answers[person, call].status, steady(answers[person, call].body, call))
        != (answer.status, steady(answer.body, call))
    ]
    assert different == []
    # Both the owner and the person in another project computed the shared card with 200 and no error.
    for person in ("member", "member_of_another_project"):
        ok = [json.loads(answers[person, call].body) for call in card_calls if answers[person, call].status == 200]
        assert ok and all(body["error"] is None and body["total"]["count"] >= 0 for body in ok)


@pytest.mark.feature("dashboards")
def test_the_canary_request_card_counts_only_what_each_person_may_open(calls, answers):
    """Every persona previews the canary request card; drafts are excluded and each sees only their own rows."""
    preview_route = "POST api/pz/dashboards/preview/"
    req_calls = [
        call for call in calls if call.name == preview_route and json.loads(call.body)["spec"]["source"] == "requests"
    ]
    assert req_calls
    expected_counts = {
        "requester": 2,
        "resolver": 2,
        "approver": 1,
        "stand_in": 1,
        "org_admin_no_other_grant": 1,
        "department_manager": 3,
        "manager_who_approves": 3,
    }
    for person in {p for p, _ in answers}:
        if person in ("anonymous", "deactivated_person"):
            continue
        want = expected_counts.get(person, 0)
        for call in req_calls:
            ans = answers[person, call]
            assert ans.status == 200, (person, call.body)
            body = json.loads(ans.body)
            assert body["error"] is None, (person, body)
            assert body["total"]["count"] == want, (person, call.body, body["total"])
            if want == 0:
                assert body["groups"] == [], (person, body["groups"])
