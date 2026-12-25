# SPDX-License-Identifier: AGPL-3.0-only

"""Recurring work: a template made again and again in one project."""

# The people and places of the tests of templates are imported, and each test names them.
# ruff: noqa: F811

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from threading import Barrier

import pytest
from django.db import connections

from projectzero.org.models import Grant
from projectzero.proj.template_models import Schedule, Template, TemplateRun
from projectzero.proj.tpl import schedules, use
from projectzero.tests.contract.test_templates_api import (  # noqa: F401 (fixtures)
    made,
    new,
    org,
    published,
    shared,
    status,
    without_examples,
    working_monday_to_friday,
)
from projectzero.tests.desk import refusal
from projectzero.tests.give import give, lend, take
from plane.db.models import Issue, Notification, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("templates")]


def today():
    return use.org_today()


def at(day, hour=0, minute=5):
    """A moment of that day; the organization's time zone is UTC in these tests."""
    return datetime.combine(day, time(hour, minute), tzinfo=UTC)


def body(org, template, **more):
    return {
        "template": template["id"],
        "project": str(org.intranet.id),
        "repeat": {"unit": "week", "every": 1},
        "values": {"employee": {"value": "Maya"}, "first_day": {"rule": "START + 2 weeks"}},
        **more,
    }


def scheduled(org, template, person="Sara", **more):
    found = org.call[person]("POST", "template-schedules/", body(org, template, **more))
    assert found.status_code == 201, found.json()
    return found.json()


def made_by(schedule_id):
    return list(TemplateRun.objects.filter(schedule_id=schedule_id).order_by("created_at"))


def notices(person, kind):
    return [one.data["pz"] for one in Notification.objects.filter(receiver=person, data__pz__kind=kind)]


def grant_of(person, project):
    return Grant.objects.get(project_id=project.id, audience__entries__user=person, revoked_at=None)


@pytest.mark.django_db(transaction=True)
def test_two_workers_count_a_due_occurrence_only_once(org):
    schedule = scheduled(org, published(org))
    when = at(today())
    barrier = Barrier(2, timeout=15)

    def start():
        try:
            barrier.wait()
            schedules._due(schedule["id"], when.date(), when)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        for future in [pool.submit(start), pool.submit(start)]:
            future.result()
    [run] = made_by(schedule["id"])
    assert run.state == "done"
    assert Issue.issue_objects.filter(project=org.intranet, name="Onboard Maya").count() == 1
    assert Schedule.objects.get(id=schedule["id"]).next_start_on == when.date() + timedelta(days=7)


def test_a_schedule_makes_each_occurrence_once_as_its_owner(org):
    template = published(org)
    start = today() + timedelta(days=1)
    schedule = scheduled(org, template, start_on=str(start))
    assert schedule["state"] == "on" and schedule["mine"] is True
    assert schedule["repeat"] == {"unit": "week", "every": 1, "days": [start.weekday()]}
    assert schedule["next_start_on"] == str(start)
    assert schedule["next_run_at"] == at(start, minute=0).isoformat().replace("+00:00", "Z")
    assert schedule["template"] == {"id": template["id"], "label": "Onboarding", "kind": "work_item"}
    assert schedule["values"] == {"employee": {"value": "Maya"}, "first_day": {"rule": "START + 2 weeks"}}
    # Not before its day.
    assert schedules.tick(at(today(), 23, 50)) == 0
    assert made_by(schedule["id"]) == []
    assert schedules.tick(at(start)) == 1
    [run] = made_by(schedule["id"])
    assert (run.state, run.created_by_id, run.project_id) == ("done", org.Sara.id, org.intranet.id)
    top = Issue.issue_objects.get(project=org.intranet, name="Onboard Maya")
    assert top.created_by_id == org.Sara.id
    found = org.call["Sara"]("GET", f"template-schedules/{schedule['id']}/").json()
    assert found["next_start_on"] == str(start + timedelta(weeks=1))
    assert (found["last_start_on"], found["last_root_id"]) == (str(start), str(top.id))
    assert found["last_run"]["state"] == "done" and found["failures"] == 0
    assert found["last_run"]["id"] == str(made_by(schedule["id"])[-1].id)
    # Once for each occurrence: the same moment again makes nothing.
    schedules.tick(at(start, 0, 20))
    assert len(made_by(schedule["id"])) == 1


def test_the_first_day_comes_from_the_rule_of_its_value(org):
    template = published(org)
    start = today()
    schedule = scheduled(org, template, start_on=str(start))
    schedules.tick(at(start))
    top = Issue.issue_objects.get(project=org.intranet, name="Onboard Maya")
    # The work item starts a week before the first day, which is two weeks after the occurrence's start.
    assert top.start_date == start + timedelta(days=7)
    assert made_by(schedule["id"])[0].schedule_id is not None


@pytest.mark.feature("templates")
def test_scheduled_date_variables_follow_the_organization_calendar(org, working_monday_to_friday, monkeypatch):
    start = working_monday_to_friday
    monkeypatch.setattr(use, "org_today", lambda: start)
    schedule = scheduled(
        org,
        published(org),
        start_on=str(start),
        values={"employee": {"value": "Maya"}, "first_day": {"rule": "WORKDAY(START, 2)"}},
    )

    assert schedules.tick(at(start)) == 1
    [run] = made_by(schedule["id"])
    assert run.state == "done"
    assert run.instances.get().values["first_day"] == "2027-01-12"
    assert Issue.issue_objects.get(project=org.intranet, name="Onboard Maya").start_date == date(2027, 1, 5)
    assert Issue.issue_objects.get(project=org.intranet, name="Order a laptop").target_date == date(2027, 1, 4)


def test_a_server_that_was_down_makes_only_the_latest_missed_occurrence(org):
    template = published(org)
    schedule = scheduled(org, template, repeat={"unit": "day", "every": 1})
    missed = today() - timedelta(days=5)
    Schedule.objects.filter(id=schedule["id"]).update(next_start_on=missed, next_run_at=at(missed, 0, 0))
    schedules.tick(at(today(), 9))
    [run] = made_by(schedule["id"])
    assert run.instances.get().start_on == today()
    assert Schedule.objects.get(id=schedule["id"]).next_start_on == today() + timedelta(days=1)


def test_days_ahead_make_the_work_before_its_start(org):
    template = published(org)
    start = today() + timedelta(days=3)
    schedule = scheduled(org, template, start_on=str(start), ahead_days=3)
    assert schedule["next_run_at"].startswith(str(today()))
    schedules.tick(at(today()))
    [run] = made_by(schedule["id"])
    assert run.instances.get().start_on == start


def test_an_owner_who_may_no_longer_create_there_pauses_it_and_the_managers_hear(org):
    template = published(org)
    schedule = scheduled(org, template)
    take(grant_of(org.Sara, org.intranet))
    schedules.tick(at(today()))
    assert made_by(schedule["id"]) == []
    paused = Schedule.objects.get(id=schedule["id"])
    assert (paused.state, paused.pause_reason, paused.next_run_at) == ("paused", "cannot_create", None)
    [sara] = notices(org.Sara, "template.schedule_paused")
    assert sara["title"] == "Onboarding in Intranet has stopped repeating"
    assert sara["text"] == (
        "Its owner can no longer add work items to this project. Nothing more is made until someone resumes it."
    )
    # Omar manages the project and does not see the template, so he is not told its name.
    [omar] = notices(org.Omar, "template.schedule_paused")
    assert omar["title"] == "Repeating work in Intranet has stopped repeating"
    assert refusal(org.call["Omar"]("PATCH", f"template-schedules/{schedule['id']}/", {"state": "on"})) == (
        403,
        "cannot_change_schedule",
    )
    found = org.call["Sara"]("PATCH", f"template-schedules/{schedule['id']}/", {"state": "on"})
    assert refusal(found) == (409, "cannot_resume")
    give(org.Sara, "editor", {"project": org.intranet.id})
    found = org.call["Sara"]("PATCH", f"template-schedules/{schedule['id']}/", {"state": "on"})
    assert found.status_code == 200, found.json()
    assert (found.json()["state"], found.json()["pause_reason"], found.json()["failures"]) == ("on", None, 0)


def test_an_owner_who_left_pauses_it(org):
    schedule = scheduled(org, published(org))
    org.Sara.is_active = False
    org.Sara.save(update_fields=["is_active"])
    schedules.tick(at(today()))
    assert Schedule.objects.get(id=schedule["id"]).pause_reason == "owner_left"
    assert len(notices(org.Omar, "template.schedule_paused")) == 1


def test_three_failures_in_a_row_pause_it_and_tell_only_the_owner(org):
    template = published(org)
    schedule = scheduled(org, template, repeat={"unit": "day", "every": 1})
    Schedule.objects.filter(id=schedule["id"]).update(values={"first_day": {"rule": "START + 2 weeks"}})
    for days in range(3):
        schedules.tick(at(today() + timedelta(days=days)))
    paused = Schedule.objects.get(id=schedule["id"])
    assert (paused.state, paused.pause_reason, paused.failures) == ("paused", "failed_three_times", 3)
    assert made_by(schedule["id"]) == []
    failed = notices(org.Sara, "template.schedule_failed")
    assert len(failed) == 2
    assert failed[0]["title"] == "Onboarding was not made in Intranet"
    assert failed[0]["text"].startswith("The work for ") and "The next one is made as planned." in failed[0]["text"]
    [last] = notices(org.Sara, "template.schedule_paused")
    assert last["text"].startswith("The work could not be made three times in a row.")
    assert notices(org.Omar, "template.schedule_paused") == []


def test_a_success_clears_the_failures(org):
    schedule = scheduled(org, published(org), repeat={"unit": "day", "every": 1})
    Schedule.objects.filter(id=schedule["id"]).update(failures=2)
    schedules.tick(at(today()))
    assert Schedule.objects.get(id=schedule["id"]).failures == 0


def test_a_schedule_is_for_its_owner_and_the_managers_of_its_project(org):
    schedule = scheduled(org, published(org))
    address = f"template-schedules/{schedule['id']}/"
    [mine] = org.call["Sara"]("GET", "template-schedules/").json()["results"]
    assert mine["id"] == schedule["id"] and mine["can"]["change"] is True
    [managed] = org.call["Omar"]("GET", f"template-schedules/?project={org.intranet.id}").json()["results"]
    assert managed["template"]["label"] is None and managed["can"]["change"] is False
    assert org.call["Omar"]("GET", "template-schedules/").json()["results"] == []
    assert org.call["Lina"]("GET", f"template-schedules/?project={org.intranet.id}").json()["results"] == []
    assert org.call["Zaid"]("GET", f"template-schedules/?project={org.intranet.id}").json()["results"] == []
    assert status(org, "Lina", "GET", address) == 404
    assert status(org, "Lina", "PATCH", address, {"state": "paused"}) == 404
    assert status(org, "Lina", "DELETE", address) == 404
    assert status(org, "Lina", "POST", f"{address}run-now/") == 404
    # A manager pauses, resumes, ends and deletes; only the owner changes what it makes.
    assert refusal(org.call["Omar"]("PATCH", address, {"ahead_days": 2})) == (403, "cannot_change_schedule")
    found = org.call["Omar"]("PATCH", address, {"state": "paused"}).json()
    assert (found["state"], found["next_run_at"], found["pause_reason"]) == ("paused", None, None)
    assert refusal(org.call["Omar"]("POST", f"{address}run-now/")) == (409, "nothing_to_make")
    schedules.tick(at(today() + timedelta(days=30)))
    assert made_by(schedule["id"]) == []
    assert org.call["Omar"]("DELETE", address).status_code == 204
    assert not Schedule.objects.filter(id=schedule["id"]).exists()


def test_the_owner_changes_what_it_makes(org):
    schedule = scheduled(org, published(org))
    address = f"template-schedules/{schedule['id']}/"
    start = today() + timedelta(days=10)
    found = org.call["Sara"]("PATCH", address, {"repeat": {"unit": "month", "every": 1}, "start_on": str(start)})
    assert found.status_code == 200, found.json()
    assert found.json()["repeat"] == {"unit": "month", "every": 1, "day": start.day}
    assert found.json()["next_start_on"] == str(start)
    found = org.call["Sara"]("PATCH", address, {"after_done_days": 3}).json()
    assert (found["repeat"], found["after_done_days"]) == (None, 3)
    found = org.call["Sara"]("PATCH", address, {"ends_on": str(start - timedelta(days=1))}).json()
    assert (found["state"], found["next_start_on"], found["next_run_at"]) == ("ended", None, None)


@pytest.mark.parametrize(
    ("change", "field", "code"),
    [
        ({"repeat": None}, "repeat", "required"),
        ({"after_done_days": 2}, "after_done_days", "not_with_repeat"),
        ({"values": {"nobody": {"value": "x"}}}, "values", {"nobody": "unknown_variable"}),
        ({"values": {"employee": {"rule": "START"}}}, "values", {"employee": "rule_for_dates_only"}),
        ({"values": {"first_day": {"rule": "START +"}}}, "values", {"first_day": "invalid_rule"}),
        ({"values": {"first_day": {"value": "soon"}}}, "values", {"first_day": "invalid"}),
        ({"values": {"employee": {"value": ""}}}, "values", {"employee": "required"}),
        ({"values": {"first_day": {"value": "x", "rule": "START"}}}, "values", {"first_day": "invalid"}),
        ({"start_on": "2020-01-01"}, "start_on", "in_the_past"),
        ({"ahead_days": 400}, "ahead_days", "max_value"),
    ],
)
def test_what_a_schedule_asks_for_is_checked(org, change, field, code):
    template = published(org)
    asked = body(org, template)
    if "values" in change:
        change = {"values": asked["values"] | change["values"]}
    found = org.call["Sara"]("POST", "template-schedules/", asked | change)
    assert refusal(found) == (422, "invalid_schedule")
    assert found.json()["details"]["fields"][field] == code


def test_a_schedule_is_made_only_where_its_owner_may_use_the_template(org):
    template = published(org)
    project_template = made(org, "Sara", new("project"))
    found = org.call["Sara"]("POST", "template-schedules/", body(org, project_template))
    assert refusal(found) == (422, "invalid_schedule")
    assert found.json()["details"]["fields"]["template"] == "not_for_projects"
    unpublished = made(org, "Sara")
    found = org.call["Sara"]("POST", "template-schedules/", body(org, unpublished))
    assert found.json()["details"]["fields"]["template"] == "not_published"
    assert status(org, "Zaid", "POST", "template-schedules/", body(org, template)) == 404
    elsewhere = body(org, template) | {"project": str(org.checks.id)}
    assert status(org, "Sara", "POST", "template-schedules/", elsewhere) == 404
    # The first occurrence is planned as a run would plan it: Zaid cannot be given work in the project.
    wrong = body(org, template)
    wrong["values"] |= {"buddy": {"value": str(org.Zaid.id)}}
    found = org.call["Sara"]("POST", "template-schedules/", wrong)
    assert refusal(found) == (422, "schedule_has_problems")
    assert [problem["code"] for problem in found.json()["details"]["problems"]] == ["not_assignable"]
    assert Schedule.objects.count() == 0


def test_the_next_one_comes_days_after_the_last_one_is_finished(org):
    schedule = scheduled(org, published(org), repeat=None, after_done_days=3)
    schedules.tick(at(today()))
    [run] = made_by(schedule["id"])
    waiting = Schedule.objects.get(id=schedule["id"])
    assert (waiting.next_start_on, waiting.next_run_at, waiting.last_start_on) == (None, None, today())
    top = Issue.issue_objects.get(id=waiting.last_root_id)
    schedules.tick(at(today() + timedelta(days=10)))
    assert len(made_by(schedule["id"])) == 1
    done = State.objects.create(project=org.intranet, name="Done", group="completed", color="#000")
    Issue.objects.filter(id=top.id).update(state=done, completed_at=at(today(), 12))
    schedules.tick(at(today(), 13))
    assert Schedule.objects.get(id=schedule["id"]).next_start_on == today() + timedelta(days=3)
    schedules.tick(at(today() + timedelta(days=3)))
    assert len(made_by(schedule["id"])) == 2


def test_only_a_work_item_comes_after_the_last_one_is_finished(org):
    template = published(org)
    Template.objects.filter(id=template["id"]).update(kind="cycle")
    found = org.call["Sara"]("POST", "template-schedules/", body(org, template, repeat=None, after_done_days=1))
    assert found.json()["details"]["fields"]["after_done_days"] == "work_items_only"


def test_run_now_makes_the_next_one_once_as_the_owner(org):
    schedule = scheduled(org, published(org), start_on=str(today() + timedelta(days=2)))
    endpoint = f"template-schedules/{schedule['id']}/run-now/"
    assert refusal(org.call["Omar"]("POST", endpoint)) == (403, "cannot_change_schedule")
    assert not made_by(schedule["id"])
    found = org.call["Sara"]("POST", endpoint)
    assert found.status_code == 200, found.json()
    assert found.json()["next_start_on"] == str(today() + timedelta(days=9))
    [run] = made_by(schedule["id"])
    assert run.created_by_id == org.Sara.id and run.instances.get().start_on == today() + timedelta(days=2)
    # At its planned time nothing more is made.
    Schedule.objects.filter(id=schedule["id"]).update(next_start_on=today() + timedelta(days=2))
    schedules.tick(at(today() + timedelta(days=2)))
    assert len(made_by(schedule["id"])) == 1


def test_a_template_with_schedules_is_deleted_only_when_they_may_pause(org):
    template = published(org)
    schedule = scheduled(org, template)
    [row] = org.call["Sara"]("GET", "templates/?origin=mine").json()["results"]
    assert row["schedules"] == 1
    found = org.call["Sara"]("DELETE", f"templates/{template['id']}/")
    assert refusal(found) == (409, "used_by_schedule") and found.json()["details"] == {"count": 1}
    assert org.call["Sara"]("DELETE", f"templates/{template['id']}/?pause_schedules=1").status_code == 204
    paused = Schedule.objects.get(id=schedule["id"])
    assert (paused.state, paused.pause_reason, paused.template_id) == ("paused", "template_gone", None)
    assert len(notices(org.Omar, "template.schedule_paused")) == 1
    # Its owner still reads what it made; a manager does not learn the template's name.
    mine = org.call["Sara"]("GET", f"template-schedules/{schedule['id']}/").json()
    assert mine["template"] == {"id": None, "label": "Onboarding", "kind": None}
    theirs = org.call["Omar"]("GET", f"template-schedules/{schedule['id']}/").json()
    assert theirs["template"]["label"] is None
    assert refusal(org.call["Sara"]("PATCH", f"template-schedules/{schedule['id']}/", {"state": "on"})) == (
        409,
        "cannot_resume",
    )


def test_a_work_item_repeats_in_one_step_from_itself(org):
    item = Issue.objects.create(project=org.intranet, name="Check the backups", workspace=org.intranet.workspace)
    saved = org.call["Sara"](
        "POST", "templates/from/", {"source": {"kind": "work_item", "id": str(item.id)}, "for_schedule": True}
    )
    assert saved.status_code == 201, saved.json()
    template = saved.json()
    schedule = scheduled(org, template, values={})
    names = [row["id"] for row in org.call["Sara"]("GET", "templates/").json()["results"]]
    assert template["id"] not in names
    repeating = org.call["Sara"]("GET", "templates/?origin=repeating").json()["results"]
    assert [row["id"] for row in repeating] == [template["id"]]
    assert org.call["Sara"]("DELETE", f"template-schedules/{schedule['id']}/").status_code == 204
    assert not Template.objects.filter(id=template["id"]).exists()


def test_repeat_on_a_work_item_makes_its_template_with_the_schedule(org):
    item = Issue.objects.create(project=org.intranet, name="Check the backups", workspace=org.intranet.workspace)
    asked = {"work_item": str(item.id), "project": str(org.intranet.id), "repeat": {"unit": "month", "every": 1}}
    found = org.call["Sara"]("POST", "template-schedules/", asked)
    assert found.status_code == 201, found.json()
    schedule = found.json()
    assert schedule["work_item"] == str(item.id) and schedule["repeat"]["day"] == today().day
    template = Template.objects.get(id=schedule["template"]["id"])
    assert (template.for_schedule, template.name_en, template.owner_id) == (True, "Check the backups", org.Sara.id)
    assert schedules.tick(at(today())) == 1
    again = Issue.issue_objects.exclude(id=item.id).get(project=org.intranet, name="Check the backups")
    # The work item it was chosen on and each one it made name it.
    for one in (item, again):
        [shown] = org.call["Sara"]("GET", f"template-schedules/?work_item={one.id}").json()["results"]
        assert shown["id"] == schedule["id"] and shown["can"]["delete"] is True
    # Whoever may open the work item sees when it comes again, and acts on nothing.
    [seen] = org.call["Lina"]("GET", f"template-schedules/?work_item={item.id}").json()["results"]
    assert seen["values"] == {} and not any(seen["can"].values())
    assert org.call["Zaid"]("GET", f"template-schedules/?work_item={item.id}").json()["results"] == []
    assert org.call["Sara"]("GET", "template-schedules/?work_item=nothing").json()["results"] == []
    # What it repeats is chosen once.
    address = f"template-schedules/{schedule['id']}/"
    changed = org.call["Sara"]("PATCH", address, {"work_item": str(again.id)})
    assert refusal(changed) == (422, "invalid_schedule")
    assert changed.json()["details"]["fields"]["work_item"] == "cannot_change"


def test_days_after_a_work_item_is_finished_count_from_that_work_item(org):
    item = Issue.objects.create(project=org.intranet, name="Check the backups", workspace=org.intranet.workspace)
    asked = {"work_item": str(item.id), "project": str(org.intranet.id), "repeat": None, "after_done_days": 2}
    found = org.call["Sara"]("POST", "template-schedules/", asked)
    assert found.status_code == 201, found.json()
    schedule = found.json()
    assert (schedule["next_start_on"], schedule["last_root_id"]) == (None, str(item.id))
    assert schedules.tick(at(today(), 9)) == 0
    done = State.objects.create(project=org.intranet, name="Done", group="completed", color="#000")
    Issue.objects.filter(id=item.id).update(state=done, completed_at=at(today(), 8))
    schedules.tick(at(today(), 9))
    assert Schedule.objects.get(id=schedule["id"]).next_start_on == today() + timedelta(days=2)


def test_repeat_on_a_work_item_leaves_nothing_when_it_is_refused(org):
    item = Issue.objects.create(project=org.intranet, name="Check the backups", workspace=org.intranet.workspace)
    other = made(org, "Sara", new("work_item"))
    asked = {"work_item": str(item.id), "project": str(org.intranet.id), "repeat": {"unit": "day", "every": 1}}
    for change, field, code in (
        ({"template": other["id"]}, "template", "not_with_work_item"),
        ({"project": str(org.checks.id)}, "work_item", "not_in_project"),
        ({"start_on": "2020-01-01"}, "start_on", "in_the_past"),
    ):
        found = org.call["Sara"]("POST", "template-schedules/", asked | change)
        assert refusal(found) == (422, "invalid_schedule")
        assert found.json()["details"]["fields"][field] == code
    assert not Template.objects.filter(for_schedule=True).exists()
    # A work item one may not open is not there; one in a project where one may not add work items is refused.
    assert status(org, "Zaid", "POST", "template-schedules/", asked) == 404
    assert not Schedule.objects.exists()


def test_the_job_is_queued_once_and_beat_asks_every_15_minutes(org):
    from plane.celery import app

    assert schedules.queue() == schedules.queue()
    entry = app.conf.beat_schedule["pz-templates-schedules"]
    assert entry["task"] == "projectzero.proj.tpl.schedule_tasks.tick"
    assert entry["schedule"].run_every == timedelta(minutes=15)


def test_manager_must_explicitly_resume_with_fresh_values_and_current_template_access(org):
    template = published(org)
    schedule = scheduled(org, template)
    path = f"template-schedules/{schedule['id']}/"

    def patch(data):
        return org.call["Omar"]("PATCH", path, data)

    paused = patch({"state": "paused"}).json()
    assert paused["values"] == {} and not paused["can"]["resume_as_me"]
    takeover = {
        "state": "on",
        "resume_as_me": True,
        "values": body(org, template)["values"] | {"employee": {"value": "New person"}},
    }
    assert refusal(patch(takeover)) == (403, "cannot_change_schedule")
    assert shared(org, "Sara", template, [{"kind": "person", "id": str(org.Omar.id)}]).status_code == 200
    managed = org.call["Omar"]("GET", path).json()
    assert managed["values"] == {} and managed["can"]["resume_as_me"] and not managed["can"]["resume"]
    assert refusal(patch({"state": "on"})) == (403, "cannot_change_schedule")
    assert patch({"state": "on", "resume_as_me": True}).status_code == 422
    assert org.call["Sara"]("GET", path).json()["values"] == schedule["values"]
    resumed = patch(takeover)
    assert resumed.status_code == 200, resumed.json()
    assert resumed.json()["owner"]["id"] == str(org.Omar.pk)
    assert resumed.json()["values"] == takeover["values"]
    assert resumed.json()["can"]["run_now"] is True
    assert org.call["Sara"]("GET", path).status_code == 404


def test_schedule_preview_uses_real_rules_and_leaves_no_private_template_or_runs(org):
    template = published(org)
    plan = org.call["Sara"]("POST", "template-schedules/preview/", body(org, template))
    assert plan.status_code == 200, plan.json()
    assert plan.json()["rows"][0]["ok"] and "Maya" in str(plan.json()["plan"])
    item = Issue.objects.create(project=org.intranet, name="Recurring review", workspace=org.intranet.workspace)
    source = {"work_item": str(item.pk), "project": str(org.intranet.id), "repeat": {"unit": "day"}}
    preview = org.call["Sara"]("POST", "template-schedules/preview/", source)
    assert preview.status_code == 200, preview.json()
    assert "Recurring review" in str(preview.json()["plan"])
    assert not Template.objects.filter(for_schedule=True).exists()
    assert not Schedule.objects.exists() and not TemplateRun.objects.exists()
    denied = org.call["Zaid"]("POST", "template-schedules/preview/", source)
    assert denied.status_code == 404
    lend(org.Zaid, item.id)
    for path in ("template-schedules/preview/", "template-schedules/"):
        reply = org.call["Zaid"]("POST", path, source)
        assert (reply.status_code, reply.json()) == (404, denied.json())


def test_edit_in_a_short_month_keeps_the_original_month_day_and_preview_at_limit(org, monkeypatch):
    template = published(org)
    start = today().replace(year=today().year + 1, month=1, day=31)
    rule = {"unit": "month", "every": 1}
    claimed = scheduled(org, template, repeat=rule, start_on=str(start))
    short = schedules._following(claimed["repeat"], start)
    assert short.month == 2 and short.day in [28, 29]
    Schedule.objects.filter(pk=claimed["id"]).update(next_start_on=short)
    monkeypatch.setattr(schedules, "MOST_PER_OWNER", 1)
    change = {"ahead_days": 3, "start_on": str(short), "repeat": rule}
    response = org.call["Sara"]("PATCH", f"template-schedules/{claimed['id']}/", change)
    assert response.json()["repeat"]["day"] == 31
    data = body(org, template, **change)
    assert status(org, "Sara", "POST", "template-schedules/preview/", data) == 200
    assert status(org, "Sara", "POST", "template-schedules/", data) == 409
