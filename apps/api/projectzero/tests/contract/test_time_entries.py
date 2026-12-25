# SPDX-License-Identifier: AGPL-3.0-only

"""Time on work items, the person's week and locked periods."""

import uuid
from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.proj import time_entries
from projectzero.proj.time_models import TimeEntry, TimeLock
from projectzero.tests.desk import caller, desk, refusal, send  # noqa: F401
from projectzero.tests.give import give, lend, take
from plane.db.models import Issue, Profile, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db]


@pytest.fixture
def web(workspace):
    return Project.objects.create(
        name="Website", identifier="WEB", workspace=workspace, network=0, is_time_tracking_enabled=True
    )


@pytest.fixture
def people(make_user, web):
    """Sara and Omar log time, Mona manages the project and Vera only reads it."""
    found = {}
    for name, role in (("sara", "editor"), ("omar", "editor"), ("mona", "manager"), ("vera", "reader")):
        found[name] = make_user(f"{name}@example.com", display_name=name.title())
        give(found[name], role, {"project": web.id})
    return type("People", (), found)


def item(project, name="Home page"):
    return Issue.objects.create(name=name, project=project)


def today():
    return timezone.now().date()


def entry(user, issue, day=None, minutes=30, **kw):
    return TimeEntry.objects.create(issue=issue, user=user, entry_date=day or today(), minutes=minutes, **kw)


def add(user, issue_id, **body):
    return caller(user)("POST", f"items/{issue_id}/time/", {"entry_date": today().isoformat(), "minutes": 30} | body)


def read(user, issue_id):
    return caller(user)("GET", f"items/{issue_id}/time/")


@pytest.mark.feature("time_tracking")
class TestByHand:
    def test_time_is_added_and_shown_on_the_item(self, web, people):
        home = item(web)
        answer = add(people.sara, home.id, minutes=90, note="  Layout  ")
        assert answer.status_code == 201
        added = answer.json()
        assert added | {"id": None} == {
            "id": None,
            "item_id": str(home.id),
            "user_id": str(people.sara.id),
            "entry_date": today().isoformat(),
            "minutes": 90,
            "note": "Layout",
            "started_at": None,
            "paused_at": None,
            "paused_seconds": 0,
            "ended_at": None,
            "running": False,
            "asks_time": False,
            "can_change": True,
        }
        entry(people.omar, home, minutes=15)
        found = read(people.sara, home.id).json()
        assert {
            key: found[key] for key in ("on", "can_log", "can_manage", "locked_until", "total_minutes", "count")
        } == {
            "on": True,
            "can_log": True,
            "can_manage": False,
            "locked_until": None,
            "total_minutes": 105,
            "count": 2,
        }
        assert {(row["user_id"], row["can_change"]) for row in found["entries"]} == {
            (str(people.sara.id), True),
            (str(people.omar.id), False),
        }

    def test_whoever_opens_the_item_sees_its_time(self, web, people):
        home = item(web)
        entry(people.sara, home, note="Layout")
        found = read(people.vera, home.id).json()
        assert (found["can_log"], found["total_minutes"], found["entries"][0]["note"]) == (False, 30, "Layout")
        assert refusal(add(people.vera, home.id)) == (403, "forbidden")

    def test_nothing_is_logged_while_the_switch_is_off(self, web, people):
        home = item(web)
        Project.objects.filter(id=web.id).update(is_time_tracking_enabled=False)
        answer = add(people.sara, home.id)
        assert refusal(answer) == (409, "time_tracking_off")
        assert "switch it on" in answer.json()["message"]
        assert (read(people.sara, home.id).json()["on"], TimeEntry.objects.count()) == (False, 0)

    def test_nothing_is_logged_on_what_is_archived(self, web, people):
        home = item(web)
        Issue.objects.filter(id=home.id).update(archived_at=today())
        assert refusal(add(people.sara, home.id)) == (409, "archived")
        other = item(web, "Contact page")
        Project.objects.filter(id=web.id).update(archived_at=timezone.now())
        assert refusal(add(people.sara, other.id)) == (409, "archived")

    @pytest.mark.parametrize(
        ("body", "wrong"),
        [
            ({"minutes": 0}, {"minutes": ["out_of_range"]}),
            ({"minutes": 24 * 60 + 1}, {"minutes": ["out_of_range"]}),
            ({"minutes": "30"}, {"minutes": ["invalid"]}),
            ({"minutes": True}, {"minutes": ["invalid"]}),
            ({"entry_date": "soon"}, {"entry_date": ["invalid"]}),
            ({"entry_date": (date.today() + timedelta(days=2)).isoformat()}, {"entry_date": ["in_future"]}),
            ({"note": "x" * 1001}, {"note": ["too_long"]}),
            ({"note": 5}, {"note": ["invalid"]}),
        ],
    )
    def test_what_cannot_be_saved(self, web, people, body, wrong):
        answer = add(people.sara, item(web).id, **body)
        assert refusal(answer) == (422, "invalid_time")
        assert answer.json()["details"] == {"fields": wrong}
        assert not TimeEntry.objects.exists()

    def test_one_cannot_tell_why_an_item_is_missing(self, web, people, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        Project.objects.filter(id=other.id).update(is_time_tracking_enabled=True)
        deleted = item(web)
        Issue.objects.filter(id=deleted.id).update(deleted_at=timezone.now())
        ids = (item(other).id, uuid.uuid4(), deleted.id)
        answers = [add(people.sara, id) for id in ids] + [read(people.sara, id) for id in ids]
        assert {(answer.status_code, answer.content) for answer in answers} == {(404, answers[0].content)}

    @pytest.mark.feature("access")
    def test_emergency_access_changes_nothing_here(self, web, make_user):
        admin, home = make_user("admin@example.com"), item(web)
        lend(admin, home.id)
        assert refusal(add(admin, home.id)) == (404, "not_found")
        assert refusal(read(admin, home.id)) == (404, "not_found")

    @pytest.mark.feature("workload")
    def test_a_request_has_time_for_its_resolvers_only(self, desk, make_user):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        assert add(desk.omar, request.issue_id, minutes=90).status_code == 201
        for person in (desk.sara, make_user("other@example.com")):
            assert refusal(add(person, request.issue_id)) == (404, "not_found")
            assert refusal(read(person, request.issue_id)) == (404, "not_found")
        seen = read(desk.omar, request.issue_id).json()
        assert (seen["on"], seen["can_log"], seen["total_minutes"], seen["cost"]) == (True, True, 90, None)
        [row] = caller(desk.omar)("GET", "time/week/").json()["rows"]
        assert (row["item"]["name"], row["total"]) == (request.issue.name, 90)

    @pytest.mark.feature("workload")
    def test_a_resolver_does_not_see_the_time_on_a_request_of_their_own(self, desk):  # noqa: F811
        own = send(desk.omar, desk.laptop)
        assert refusal(read(desk.omar, own.issue_id)) == (404, "not_found")

    @pytest.mark.feature("workload")
    def test_the_cost_of_a_request_is_for_who_sets_the_rate(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        add(desk.omar, request.issue_id, minutes=90)
        path = f"departments/{desk.it.id}/rate/"
        body = {"amount": "100", "currency": "USD"}
        assert caller(desk.mona)("GET", path).json() == {"amount": None, "currency": "USD"}
        assert caller(desk.omar)("PUT", path, body).status_code == 403
        assert caller(desk.mona)("PUT", path, body).json() == {"amount": "100.00", "currency": "USD"}
        assert read(desk.mona, request.issue_id).json()["cost"] == {"amount": "150.00", "currency": "USD"}
        assert read(desk.omar, request.issue_id).json()["cost"] is None
        assert caller(desk.mona)("PUT", path, {"amount": "-1", "currency": "USD"}).status_code == 422
        caller(desk.mona)("PUT", path, body | {"amount": None})
        assert read(desk.mona, request.issue_id).json()["cost"] is None

    def test_one_who_is_not_signed_in(self, web, client):
        assert client.get(f"/api/pz/items/{item(web).id}/time/").status_code == 401
        assert client.get("/api/pz/time/week/").status_code == 401


def start(user, issue_id, body=None):
    return caller(user)("POST", f"items/{issue_id}/time/timer/", body)


def timer(user):
    return caller(user)("GET", "time/timer/").json()


def control(user, action, entry_id, **extra):
    return caller(user)("POST", f"time/timer/{action}/", {"entry_id": str(entry_id), **extra})


@pytest.mark.feature("time_tracking")
class TestTimer:
    def test_a_timer_runs_and_stops(self, web, people):
        home = item(web)
        answer = start(people.sara, home.id, {"note": "Header"})
        assert answer.status_code == 201
        assert answer.json()["stopped"] is None
        running = answer.json()["entry"]
        assert (running["running"], running["minutes"], running["note"]) == (True, 0, "Header")
        shown = timer(people.sara)
        assert shown["running"]["id"] == running["id"]
        assert shown["running"]["item"] == {
            "id": str(home.id),
            "name": "Home page",
            "project_id": str(web.id),
            "project_identifier": "WEB",
            "sequence_id": home.sequence_id,
        }
        TimeEntry.objects.filter(id=running["id"]).update(started_at=timezone.now() - timedelta(minutes=90))
        stopped = caller(people.sara)("POST", "time/timer/stop/", {"note": "Header and menu"})
        assert stopped.status_code == 200
        assert (stopped.json()["running"], stopped.json()["minutes"], stopped.json()["note"]) == (
            False,
            90,
            "Header and menu",
        )
        assert timer(people.sara) == {"running": None, "timers": [], "asks": [], "can_log": True}

    def test_a_short_timer_counts_one_minute(self, web, people):
        start(people.sara, item(web).id)
        assert caller(people.sara)("POST", "time/timer/stop/").json()["minutes"] == 1

    def test_timers_are_independent_per_person_and_item(self, web, people):
        home, contact = item(web), item(web, "Contact page")
        first = start(people.sara, home.id).json()["entry"]["id"]
        TimeEntry.objects.filter(id=first).update(started_at=timezone.now() - timedelta(minutes=20))
        second = start(people.sara, contact.id).json()
        assert second["stopped"] is None
        second_id = second["entry"]["id"]
        assert [row["id"] for row in timer(people.sara)["timers"]] == [first, second_id]
        assert refusal(caller(people.sara)("POST", "time/timer/stop/")) == (409, "choose_timer")
        assert start(people.omar, home.id).status_code == 201
        assert TimeEntry.objects.filter(time_entries.RUNNING).count() == 3
        for action in ("pause", "resume", "stop"):
            assert refusal(control(people.omar, action, first)) == (404, "not_found")
            assert refusal(control(people.sara, action, "typo")) == (422, "invalid_time")
        assert refusal(caller(people.sara)("POST", "time/timer/pause/")) == (422, "invalid_time")
        assert control(people.sara, "stop", first).json()["minutes"] == 20
        assert refusal(control(people.sara, "stop", first)) == (404, "not_found")
        assert timer(people.sara)["running"]["id"] == second_id
        assert timer(people.omar)["running"]["item_id"] == str(home.id)
        assert start(people.sara, home.id).status_code == 201

    def test_pause_resume_and_stop_round_only_the_active_seconds_once(self, web, people, monkeypatch):
        home = item(web)
        now = timezone.now()
        monkeypatch.setattr(timezone, "now", lambda: now)
        initial = start(people.sara, home.id).json()["entry"]
        key = initial["id"]
        now += timedelta(seconds=44, microseconds=500000)
        paused = control(people.sara, "pause", key).json()
        assert not paused["running"] and paused["paused_at"] and paused["minutes"] == 0
        assert timer(people.sara)["running"] is None
        assert refusal(start(people.sara, home.id)) == (409, "timer_running")
        assert refusal(change(people.sara, key, {"minutes": 3})) == (409, "running")
        now += timedelta(hours=15, microseconds=250000)
        assert time_entries.settle() == 0
        assert control(people.sara, "pause", key).json() == paused
        resumed = control(people.sara, "resume", key).json()
        assert resumed["started_at"] == initial["started_at"]
        assert resumed["running"] and resumed["paused_at"] is None and resumed["paused_seconds"] == 54000.25
        now += timedelta(seconds=46)
        assert control(people.sara, "resume", key).json() == resumed
        control(people.sara, "pause", key)
        now += timedelta(minutes=4)
        stopped = control(people.sara, "stop", key).json()
        assert stopped["minutes"] == 2
        assert stopped["paused_at"] is None and stopped["paused_seconds"] == 54240.25
        assert not stopped["running"] and not stopped["asks_time"]
        assert stopped["entry_date"] == initial["entry_date"]

    def test_upkeep_and_late_actions_cap_only_active_hours(self, web, people):
        now = timezone.now()
        started = now - timedelta(hours=14)
        pause = timedelta(hours=2, minutes=1)
        active = entry(people.sara, item(web), minutes=0, started_at=started, paused_duration=pause)
        paused = entry(
            people.sara, item(web, "Paused"), minutes=0, started_at=started, paused_at=started + timedelta(minutes=5)
        )
        assert time_entries.settle(now=now) == 0
        assert time_entries.settle(now=now + timedelta(minutes=2)) == 1
        active.refresh_from_db()
        assert active.ended_at == started + pause + timedelta(hours=12)
        assert (active.minutes, active.asks_time) == (720, True)
        late = entry(people.sara, item(web, "Late"), minutes=0, started_at=started)
        stopped = control(people.sara, "pause", late.id).json()
        assert (stopped["minutes"], stopped["asks_time"], stopped["paused_at"]) == (720, True, None)
        status = timer(people.sara)
        assert status["running"] is None
        assert [row["id"] for row in status["timers"]] == [str(paused.id)]
        assert {row["id"] for row in status["asks"]} == {str(active.id), str(late.id)}

    def test_disabled_logging_allows_ending_an_existing_timer_only(self, web, people):
        key = start(people.sara, item(web).id).json()["entry"]["id"]
        control(people.sara, "pause", key)
        Project.objects.filter(pk=web.id).update(is_time_tracking_enabled=False)
        [shown] = timer(people.sara)["timers"]
        assert not shown["can_change"] and shown["can_stop"]
        assert refusal(control(people.sara, "resume", key)) == (409, "time_tracking_off")
        assert refusal(control(people.sara, "stop", key, note="No")) == (409, "time_tracking_off")
        assert control(people.sara, "stop", key).status_code == 200

    def test_the_database_keeps_one_running_timer(self, web, people):
        home = item(web)
        TimeEntry.objects.create(issue=home, user=people.sara, started_at=timezone.now(), entry_date=today())
        with pytest.raises(IntegrityError), transaction.atomic():
            TimeEntry.objects.create(issue=home, user=people.sara, started_at=timezone.now(), entry_date=today())

    def test_nothing_to_stop(self, web, people):
        assert refusal(caller(people.sara)("POST", "time/timer/stop/")) == (404, "not_found")

    def test_a_timer_needs_what_time_by_hand_needs(self, web, people):
        home = item(web)
        assert refusal(start(people.vera, home.id)) == (403, "forbidden")
        Project.objects.filter(id=web.id).update(is_time_tracking_enabled=False)
        assert refusal(start(people.sara, home.id)) == (409, "time_tracking_off")

    def test_a_timer_left_for_twelve_hours_stops_and_asks(self, web, people):
        home = item(web)
        started = timezone.now() - timedelta(hours=13)
        left = entry(people.sara, home, minutes=0, started_at=started)
        shown = timer(people.sara)
        assert shown["running"] is None
        [asked] = shown["asks"]
        assert (asked["id"], asked["minutes"], asked["asks_time"], asked["item"]["id"]) == (
            str(left.id),
            720,
            True,
            str(home.id),
        )
        assert TimeEntry.objects.get(id=left.id).ended_at == started + timedelta(hours=12)
        answer = caller(people.sara)("PATCH", f"time/entries/{left.id}/", {"minutes": 300})
        assert (answer.json()["minutes"], answer.json()["asks_time"]) == (300, False)
        assert timer(people.sara)["asks"] == []

    def test_the_job_stops_every_long_timer(self, web, people):
        home = item(web)
        long_ago = timezone.now() - timedelta(hours=12, minutes=1)
        for user in (people.sara, people.omar):
            entry(user, home, minutes=0, started_at=long_ago)
        entry(people.mona, home, minutes=0, started_at=timezone.now() - timedelta(hours=1))
        time_entries.tick({})
        assert sorted(TimeEntry.objects.values_list("asks_time", flat=True)) == [False, True, True]
        assert TimeEntry.objects.filter(time_entries.RUNNING).get().user_id == people.mona.id
        assert time_entries.settle() == 0

    def test_a_timer_on_an_item_one_can_no_longer_open(self, web, people, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        Project.objects.filter(id=other.id).update(is_time_tracking_enabled=True)
        grant = give(people.sara, "editor", {"project": other.id})
        start(people.sara, item(other).id)
        take(grant)
        shown = timer(people.sara)["running"]
        assert (shown["item"], shown["can_change"]) == (None, False)
        assert shown["can_stop"]
        assert refusal(control(people.sara, "pause", shown["id"])) == (404, "not_found")
        assert refusal(control(people.sara, "stop", shown["id"], note="No")) == (404, "not_found")
        assert control(people.sara, "stop", shown["id"]).status_code == 200
        assert timer(people.sara)["timers"] == []

    def test_who_logs_time_at_all(self, web, people, make_user):
        assert (timer(people.sara)["can_log"], timer(people.vera)["can_log"]) == (True, False)
        assert timer(make_user("new@example.com"))["can_log"] is False
        entry(people.sara, item(web))
        Project.objects.filter(id=web.id).update(is_time_tracking_enabled=False)
        assert (timer(people.sara)["can_log"], timer(people.omar)["can_log"]) == (True, False), "Sara has her time"

    def test_a_long_timer_one_cannot_correct_asks_nothing(self, web, people, workspace):
        home, days_ago = item(web), today() - timedelta(days=3)
        entry(people.sara, home, days_ago, minutes=0, started_at=timezone.now() - timedelta(days=3))
        assert len(timer(people.sara)["asks"]) == 1
        lock(people.mona, web.id, (today() - timedelta(days=1)).isoformat())
        assert timer(people.sara)["asks"] == [], "its day is locked"
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        Project.objects.filter(id=other.id).update(is_time_tracking_enabled=True)
        grant = give(people.sara, "editor", {"project": other.id})
        entry(people.sara, item(other), minutes=0, started_at=timezone.now() - timedelta(hours=13))
        take(grant)
        assert timer(people.sara)["asks"] == [], "its item cannot be opened"
        assert TimeEntry.objects.filter(asks_time=True, minutes=720).count() == 2, "both keep their 12 hours"


def change(user, entry_id, body):
    return caller(user)("PATCH", f"time/entries/{entry_id}/", body)


def delete(user, entry_id):
    return caller(user)("DELETE", f"time/entries/{entry_id}/")


@pytest.mark.feature("time_tracking")
class TestChanging:
    def test_one_changes_and_deletes_ones_own_time(self, web, people):
        mine = entry(people.sara, item(web), note="Layout")
        answer = change(people.sara, mine.id, {"minutes": 45, "note": "Layout and menu"})
        assert (answer.status_code, answer.json()["minutes"], answer.json()["note"]) == (200, 45, "Layout and menu")
        assert delete(people.sara, mine.id).status_code == 204
        assert not TimeEntry.objects.exists()
        assert not AuditEntry.objects.filter(action__startswith="time.").exists(), "one's own time is not audited"

    def test_nobody_else_but_a_manager(self, web, people):
        hers = entry(people.sara, item(web))
        assert refusal(change(people.omar, hers.id, {"minutes": 1})) == (403, "forbidden")
        assert refusal(delete(people.vera, hers.id)) == (403, "forbidden")
        assert TimeEntry.objects.get(id=hers.id).minutes == 30

    def test_a_manager_changes_anybodys_time_and_it_is_audited(self, web, people):
        home = item(web)
        hers = entry(people.sara, home, note="Private words")
        answer = change(people.mona, hers.id, {"minutes": 60, "note": "Kept"})
        assert answer.status_code == 200
        record = AuditEntry.objects.get(action="time.entry_changed")
        assert (str(record.target_id), record.target_ref, str(record.project_id)) == (
            str(home.id),
            f"WEB-{home.sequence_id}",
            str(web.id),
        )
        assert (record.before, record.after) == (
            {"user_id": str(people.sara.id), "entry_date": today().isoformat(), "minutes": 30},
            {"user_id": str(people.sara.id), "entry_date": today().isoformat(), "minutes": 60},
        )
        change(people.mona, hers.id, {"note": "Only the note"})
        assert AuditEntry.objects.filter(action="time.entry_changed").count() == 1, "a note alone is not recorded"
        assert delete(people.mona, hers.id).status_code == 204
        assert AuditEntry.objects.get(action="time.entry_deleted").before["minutes"] == 60
        assert "Private" not in str(list(AuditEntry.objects.values("before", "after")))

    def test_a_running_timer_is_stopped_before_it_is_changed(self, web, people):
        running = start(people.sara, item(web).id).json()["entry"]
        assert refusal(change(people.sara, running["id"], {"minutes": 5})) == (409, "running")
        assert delete(people.sara, running["id"]).status_code == 204, "a timer may be thrown away"

    def test_what_is_changed_follows_the_rules_of_adding(self, web, people):
        mine = entry(people.sara, item(web))
        answer = change(people.sara, mine.id, {"entry_date": (today() + timedelta(days=3)).isoformat()})
        assert answer.json()["details"] == {"fields": {"entry_date": ["in_future"]}}

    def test_an_entry_on_an_item_one_cannot_open(self, web, people, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        theirs = entry(people.omar, item(other))
        assert refusal(change(people.mona, theirs.id, {"minutes": 1})) == (404, "not_found")
        assert refusal(delete(people.sara, uuid.uuid4())) == (404, "not_found")


def lock(user, project_id, until):
    return caller(user)("PUT", f"projects/{project_id}/time/lock/", {"locked_until": until})


@pytest.mark.feature("time_tracking")
class TestLock:
    def test_a_manager_locks_and_unlocks_a_period(self, web, people):
        week_ago = (today() - timedelta(days=7)).isoformat()
        answer = lock(people.mona, web.id, week_ago)
        assert (answer.status_code, answer.json()) == (200, {"locked_until": week_ago, "can_manage": True})
        assert caller(people.vera)("GET", f"projects/{web.id}/time/lock/").json() == {
            "locked_until": week_ago,
            "can_manage": False,
        }
        assert lock(people.mona, web.id, week_ago).status_code == 200
        assert lock(people.mona, web.id, None).json() == {"locked_until": None, "can_manage": True}
        assert not TimeLock.objects.exists()
        records = AuditEntry.objects.filter(action="time.lock_changed").order_by("at", "id")
        assert [(row.before, row.after) for row in records] == [
            ({"locked_until": None}, {"locked_until": week_ago}),
            ({"locked_until": week_ago}, {"locked_until": None}),
        ], "the same day again changes nothing"
        assert {row.target_ref for row in records} == {"WEB"}

    def test_a_lock_cannot_cover_running_or_paused_timers(self, web, people):
        key = start(people.sara, item(web).id).json()["entry"]["id"]
        assert refusal(lock(people.mona, web.id, today().isoformat())) == (409, "open_timers")
        control(people.sara, "pause", key)
        assert refusal(lock(people.mona, web.id, today().isoformat())) == (409, "open_timers")
        assert not TimeLock.objects.exists()
        control(people.sara, "stop", key)
        assert lock(people.mona, web.id, today().isoformat()).status_code == 200
        assert refusal(start(people.sara, item(web, "Other").id)) == (409, "locked")

    def test_an_existing_lock_blocks_every_transition(self, web, people):
        key = start(people.sara, item(web).id).json()["entry"]["id"]
        TimeLock.objects.create(project=web, locked_until=today())
        assert not timer(people.sara)["running"]["can_stop"]
        for action in ("pause", "resume", "stop"):
            assert refusal(control(people.sara, action, key)) == (409, "locked")

    def test_only_a_manager_locks(self, web, people):
        assert refusal(lock(people.sara, web.id, today().isoformat())) == (403, "forbidden")
        assert not TimeLock.objects.exists()

    def test_a_project_one_cannot_read_looks_like_none(self, web, people, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        for project_id in (other.id, uuid.uuid4()):
            assert refusal(caller(people.mona)("GET", f"projects/{project_id}/time/lock/")) == (404, "not_found")
            assert refusal(lock(people.mona, project_id, None)) == (404, "not_found")

    def test_a_lock_is_on_a_past_day(self, web, people):
        answer = lock(people.mona, web.id, (today() + timedelta(days=2)).isoformat())
        assert answer.json()["details"] == {"fields": {"locked_until": ["in_future"]}}
        assert lock(people.mona, web.id, "soon").json()["details"] == {"fields": {"locked_until": ["invalid"]}}

    def test_nothing_on_or_before_the_locked_day_changes(self, web, people):
        home = item(web)
        last_week, yesterday = today() - timedelta(days=7), today() - timedelta(days=1)
        old, new = entry(people.sara, home, last_week), entry(people.sara, home, today())
        lock(people.mona, web.id, yesterday.isoformat())
        answer = add(people.sara, home.id, entry_date=yesterday.isoformat())
        assert refusal(answer) == (409, "locked")
        assert answer.json()["details"] == {"locked_until": yesterday.isoformat()}
        assert yesterday.isoformat() in answer.json()["message"]
        assert refusal(change(people.sara, old.id, {"minutes": 1})) == (409, "locked")
        assert refusal(change(people.mona, old.id, {"minutes": 1})) == (409, "locked"), "a manager unlocks first"
        assert refusal(delete(people.sara, old.id)) == (409, "locked")
        assert refusal(change(people.sara, new.id, {"entry_date": last_week.isoformat()})) == (409, "locked")
        assert change(people.sara, new.id, {"minutes": 50}).status_code == 200
        found = read(people.sara, home.id).json()
        assert found["locked_until"] == yesterday.isoformat()
        assert {row["id"]: row["can_change"] for row in found["entries"]} == {str(old.id): False, str(new.id): True}


@pytest.mark.feature("time_tracking")
class TestWeek:
    START = date(2026, 11, 2)  # a Monday

    def week(self, user, start=None):
        return caller(user)("GET", "time/week/" + (f"?start={start}" if start else "")).json()

    def test_the_week_by_item_and_day(self, web, people):
        home, contact = item(web), item(web, "Contact page")
        entry(people.sara, home, self.START, 60)
        entry(people.sara, home, self.START, 30)
        entry(people.sara, home, self.START + timedelta(days=2), 15)
        entry(people.sara, contact, self.START + timedelta(days=6), 120)
        entry(people.sara, contact, self.START + timedelta(days=7), 500)
        entry(people.omar, home, self.START, 45)
        found = self.week(people.sara, self.START.isoformat())
        assert found["start"] == "2026-11-02"
        assert found["days"][-1] == "2026-11-08"
        assert [(row["item"]["id"], row["minutes"], row["total"]) for row in found["rows"]] == [
            (str(home.id), [90, 0, 15, 0, 0, 0, 0], 105),
            (str(contact.id), [0, 0, 0, 0, 0, 0, 120], 120),
        ]
        assert (found["totals"], found["total"]) == ([90, 0, 15, 0, 0, 0, 120], 225)

    def test_a_week_starts_on_the_persons_first_day(self, web, people):
        wednesday = self.START + timedelta(days=2)
        assert time_entries.week_start(people.sara, wednesday) == date(2026, 11, 1), "Plane's default is Sunday"
        Profile.objects.filter(user=people.sara).update(start_of_the_week=1)
        assert time_entries.week_start(people.sara, wednesday) == self.START
        assert self.week(people.sara)["start"] == time_entries.week_start(people.sara, today()).isoformat()

    def test_the_running_timer_has_its_row(self, web, people):
        home = item(web)
        start(people.sara, home.id)
        [row] = self.week(people.sara, time_entries.week_start(people.sara, today()).isoformat())["rows"]
        assert (row["item"]["id"], row["running"], row["total"]) == (str(home.id), True, 0)

    def test_all_open_timers_have_week_rows_without_committed_minutes(self, web, people):
        first = start(people.sara, item(web).id).json()["entry"]
        second = start(people.sara, item(web, "Other").id).json()["entry"]
        control(people.sara, "pause", first["id"])
        assert timer(people.sara)["running"]["id"] == second["id"]
        result = self.week(people.sara, first["entry_date"])
        assert result["total"] == 0 and len(result["rows"]) == 2
        assert all(row["running"] for row in result["rows"])

    def test_time_on_items_one_can_no_longer_open_keeps_no_names(self, web, people, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        entry(people.sara, item(other, "Secret plan"), self.START, 40)
        entry(people.sara, item(web), self.START + timedelta(days=1), 10)
        found = self.week(people.sara, self.START.isoformat())
        assert [(row["item"] and row["item"]["name"], row["total"]) for row in found["rows"]] == [
            ("Home page", 10),
            (None, 40),
        ]
        assert found["total"] == 50

    def test_a_day_that_is_no_day(self, people):
        answer = caller(people.sara)("GET", "time/week/?start=monday")
        assert refusal(answer) == (422, "invalid_time")
