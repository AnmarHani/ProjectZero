# SPDX-License-Identifier: AGPL-3.0-only

import json
from datetime import date, datetime, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.mail_models import Email
from projectzero.items import personal, repeat
from projectzero.items.personal_models import PersonalTask
from projectzero.tests.give import give
from projectzero.tests.unit.test_mail import relay  # noqa: F401
from plane.celery import app
from plane.db.models import Issue, IssueAssignee, Notification, Project, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("personal_tasks")]

URL = "/api/pz/me/personal-tasks/"


@pytest.fixture
def signed_in(make_user):
    def sign_in(name):
        client = Client()
        client.force_login(make_user(f"{name}@example.com"))

        def send(method, path="", body=None):
            return client.generic(method.upper(), URL + path, json.dumps(body), "application/json")

        return send

    return sign_in


@pytest.fixture
def sara(signed_in):
    return signed_in("sara")


def titles(person):
    return [task["title"] for task in person("get").json()["results"]]


@pytest.mark.feature("personal_tasks")
def test_keeps_what_the_person_wrote(sara):
    task = {
        "title": "Renew passport",
        "notes": "Two photos",
        "due_on": "2026-12-20",
        "priority": "high",
        "checklist": [{"text": "Photos", "done": True}, {"text": "Form", "done": False}],
    }
    made = sara("post", body=task)
    assert made.status_code == 201
    given = {key: made.json()[key] for key in ("id", "created_at")}
    assert made.json() == {**task, **given, "remind_at": None, "repeat": None, "done_at": None}
    assert sara("get").json() == {"results": [made.json()]}

    path = f"{made.json()['id']}/"
    changed = sara("patch", path, {"priority": "none", "due_on": None}).json()
    assert changed == made.json() | {"priority": "none", "due_on": None}
    assert sara("patch", path, {"done": True}).json()["done_at"]
    assert sara("patch", path, {"done": False}).json()["done_at"] is None
    assert sara("delete", path).status_code == 204
    assert titles(sara) == []


def test_the_next_one_due_comes_first_and_finished_ones_last(sara):
    for title, rest in {
        "no date": {},
        "later": {"due_on": "2027-01-01"},
        "done": {"due_on": "2026-01-01", "done": True},
        "soon": {"due_on": "2026-12-18"},
    }.items():
        assert sara("post", body={"title": title, **rest}).status_code == 201
    assert titles(sara) == ["soon", "later", "no date", "done"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "title"),
        ({"title": "  "}, "title"),
        ({"title": "x" * 256}, "title"),
        ({"title": "x", "priority": "highest"}, "priority"),
        ({"title": "x", "due_on": "tomorrow"}, "due_on"),
        ({"title": "x", "checklist": [{"done": True}]}, "checklist"),
        ({"title": "x", "checklist": [{"text": "x"}] * 101}, "checklist"),
    ],
)
def test_names_the_answer_that_needs_a_correction(sara, body, field):
    response = sara("post", body=body)
    assert (response.status_code, response.json()["code"]) == (422, "invalid")
    assert list(response.json()["details"]["fields"]) == [field]
    assert titles(sara) == []


@pytest.mark.feature("personal_tasks")
def test_exists_for_nobody_else(sara, signed_in):
    path = f"{sara('post', body={'title': 'Doctor'}).json()['id']}/"
    omar = signed_in("omar")
    assert titles(omar) == []
    unknown = omar("patch", "11111111-1111-4111-8111-111111111111/", {"title": "Mine"})
    for method in ("patch", "delete"):
        answer = omar(method, path, {"title": "Mine"})
        assert (answer.status_code, answer.content) == (404, unknown.content)
    assert titles(sara) == ["Doctor"]
    assert Client().get(URL).status_code == 401
    assert not AuditEntry.objects.exists()


@pytest.mark.feature("personal_tasks")
def test_cannot_be_asked_for_without_naming_the_owner():
    for ask in (PersonalTask.objects.all, PersonalTask.objects.count, lambda: PersonalTask.objects.get(title="x")):
        with pytest.raises(RuntimeError, match="objects.of"):
            ask()


def in_minutes(minutes):
    return (timezone.now() + timedelta(minutes=minutes)).isoformat()


def pass_time(task):
    """The moment of the reminder comes."""
    earlier = timezone.now() - timedelta(minutes=1)
    sara = User.objects.get(email="sara@example.com")
    PersonalTask.objects.of(sara.id).filter(id=task["id"]).update(remind_at=earlier)
    Job.objects.filter(kind="items.remind").update(run_at=earlier)


@pytest.mark.feature("personal_tasks")
class TestReminder:
    @pytest.fixture(autouse=True)
    def installed(self, monkeypatch, workspace):
        monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)

    def test_tells_the_owner_once_in_the_inbox_and_by_email(self, sara, relay):  # noqa: F811
        task = sara("post", body={"title": "Call the bank", "due_on": "2026-12-20", "remind_at": in_minutes(5)}).json()
        jobs.run_due()
        assert not Notification.objects.exists(), "too early"
        pass_time(task)
        jobs.run_due()
        jobs.run_due()
        notice = Notification.objects.get()
        assert notice.receiver.email == "sara@example.com"
        assert (notice.title, notice.data["pz"]["open"]["type"]) == ("Reminder: Call the bank", "personal_task")
        assert notice.data["pz"]["open"]["page"].endswith(f"/personal-tasks/?task={task['id']}")
        assert [message["Subject"] for _, _, message in relay.sent] == ["Reminder: Call the bank"]

    @pytest.mark.feature("personal_tasks")
    def test_leaves_nothing_for_others_to_read(self, sara, relay):  # noqa: F811
        task = sara("post", body={"title": "MARKER", "remind_at": in_minutes(5)}).json()
        relay.refuse["connect"] = ConnectionRefusedError()
        pass_time(task)
        jobs.run_due()
        assert not AuditEntry.objects.exists()
        assert all(job.private for job in Job.objects.all())
        email = Email.objects.get()
        assert (email.private, email.recipient) == (True, "")

    @pytest.mark.parametrize("change", [{"done": True}, {"remind_at": None}, None])
    def test_a_task_that_is_done_or_gone_reminds_nobody(self, sara, relay, change):  # noqa: F811
        task = sara("post", body={"title": "Call", "remind_at": in_minutes(5)}).json()
        if change:
            sara("patch", f"{task['id']}/", change)
            Job.objects.filter(kind="items.remind").update(run_at=timezone.now())
        else:
            sara("delete", f"{task['id']}/")
            Job.objects.filter(kind="items.remind").update(run_at=timezone.now())
        jobs.run_due()
        assert not Notification.objects.exists()

    def test_another_time_takes_the_place_of_the_first(self, sara, relay):  # noqa: F811
        task = sara("post", body={"title": "Call", "remind_at": in_minutes(5)}).json()
        later = timezone.now() + timedelta(days=2)
        sara("patch", f"{task['id']}/", {"remind_at": later.isoformat()})
        assert [job.run_at for job in Job.objects.filter(kind="items.remind")] == [later]


def rule(unit, every=1, **kw):
    return {"unit": unit, "every": every, **kw}


@pytest.mark.feature("personal_tasks")
@pytest.mark.parametrize(
    ("given", "last", "today", "expected"),
    [
        (rule("day"), "2026-12-17", "2026-12-17", "2026-12-18"),
        (rule("day"), "2026-12-17", "2026-12-10", "2026-12-18"),
        (rule("day", 3), "2026-12-01", "2026-12-17", "2026-12-19"),
        # 17 December 2026 is a Thursday.
        (rule("week"), "2026-12-17", "2026-12-17", "2026-12-24"),
        (rule("week", days=[0, 3]), "2026-12-17", "2026-12-17", "2026-12-21"),
        (rule("week", 2, days=[0, 3]), "2026-12-17", "2026-12-17", "2026-12-28"),
        (rule("week", 2, days=[0, 3]), "2026-12-14", "2026-12-14", "2026-12-17"),
        (rule("month"), "2026-12-17", "2027-03-20", "2027-04-17"),
        (rule("month"), "2027-01-31", "2027-01-31", "2027-02-28"),
        (rule("month", 3), "2026-12-17", "2026-12-17", "2027-03-17"),
        (rule("year"), "2028-02-29", "2028-02-29", "2029-02-28"),
    ],
)
def test_next_date(given, last, today, expected):
    last, today = date.fromisoformat(last), date.fromisoformat(today)
    assert repeat.next_date(repeat.starting(given, last), last, today).isoformat() == expected


@pytest.mark.parametrize(("week_starts", "expected"), [(0, "2026-12-20"), (6, "2026-12-27")])
def test_every_second_week_follows_the_persons_week(week_starts, expected):
    """Sunday the 20th is in the same week as Thursday the 17th only for someone whose week starts on Monday."""
    thursday = date(2026, 12, 17)
    given = repeat.starting(rule("week", 2, days=[3, 6]), thursday)
    assert repeat.next_date(given, thursday, thursday, week_starts).isoformat() == expected


def test_the_31st_comes_back_after_a_short_month():
    end = date(2027, 1, 31)
    monthly = repeat.starting(rule("month"), end)
    february = repeat.next_date(monthly, end, end)
    assert repeat.next_date(monthly, february, february) == date(2027, 3, 31)


@pytest.mark.feature("personal_tasks")
class TestRepeat:
    @pytest.fixture(autouse=True)
    def on_thursday(self, monkeypatch, workspace):
        monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
        monkeypatch.setattr(personal, "today", lambda user: date(2026, 12, 17))

    @staticmethod
    def waiting(person):
        return [task for task in person("get").json()["results"] if not task["done_at"]]

    def test_the_next_one_comes_when_one_is_done(self, sara):
        User.objects.filter(email="sara@example.com").update(user_timezone="Europe/Berlin")
        sent = {
            "title": "Water the plants",
            "notes": "Not the cactus",
            "priority": "low",
            "due_on": "2027-03-27",
            "checklist": [{"text": "Balcony", "done": True}],
            "repeat": rule("day", 2),
            "remind_at": "2027-03-27T09:00:00+01:00",
        }
        task = sara("post", body=sent).json()
        done = sara("patch", f"{task['id']}/", {"done": True}).json()
        assert done["done_at"]
        [new] = self.waiting(sara)
        assert new["id"] != task["id"]
        assert (new["due_on"], new["repeat"], new["priority"]) == ("2027-03-29", rule("day", 2), "low")
        assert new["checklist"] == [{"text": "Balcony", "done": False}]
        # The clocks changed on the 28th. Nine in the morning stays nine in the morning.
        assert datetime.fromisoformat(new["remind_at"]) == datetime.fromisoformat("2027-03-29T09:00:00+02:00")
        assert Job.objects.filter(dedupe_key=f"remind:{new['id']}").exists()

    def test_taking_the_tick_back_takes_the_next_one_back(self, sara):
        path = f"{sara('post', body={'title': 'Report', 'repeat': rule('week')}).json()['id']}/"
        for _ in range(2):
            sara("patch", path, {"done": True})
            assert len(titles(sara)) == 2
            sara("patch", path, {"done": True})
            assert len(titles(sara)) == 2, "a second tick makes no second one"
            sara("patch", path, {"done": False})
            assert len(titles(sara)) == 1

    def test_a_next_one_that_was_worked_on_stays(self, sara):
        path = f"{sara('post', body={'title': 'Report', 'repeat': rule('week')}).json()['id']}/"
        sara("patch", path, {"done": True})
        [new] = self.waiting(sara)
        sara("patch", f"{new['id']}/", {"notes": "Already begun"})
        sara("patch", path, {"done": False})
        assert len(titles(sara)) == 2
        sara("patch", path, {"done": True})
        assert len(titles(sara)) == 2

    def test_the_date_and_the_rule_go_together(self, sara):
        path = f"{sara('post', body={'title': 'Report'}).json()['id']}/"
        assert sara("patch", path, {"repeat": rule("week")}).json()["due_on"] == "2026-12-17"
        moved = sara("patch", path, {"due_on": "2026-12-21"}).json()
        assert moved["repeat"] == rule("week", days=[0])
        twice = sara("patch", path, {"repeat": rule("week", days=[3, 0, 3])}).json()
        assert twice["repeat"]["days"] == [0, 3]
        assert sara("patch", path, {"due_on": "2026-12-22"}).json()["repeat"]["days"] == [0, 3]
        assert sara("patch", path, {"repeat": rule("month")}).json()["repeat"] == rule("month")
        assert sara("patch", path, {"due_on": None}).json()["repeat"] is None

    @pytest.mark.parametrize("wrong", [rule("hour"), rule("day", 0), rule("day", 100), rule("week", days=[7]), {}])
    def test_refuses_what_is_no_rule(self, sara, wrong):
        assert sara("post", body={"title": "Report", "repeat": wrong}).status_code == 422


@pytest.mark.feature("personal_tasks")
class TestMove:
    @pytest.fixture
    def project(self, workspace):
        return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)

    @staticmethod
    def told(monkeypatch):
        calls = []
        for name in ("issue_activity", "issue_description_version_task", "model_activity"):
            monkeypatch.setattr(getattr(personal, name), "delay", lambda name=name, **kwargs: calls.append(name))
        return calls

    def test_becomes_a_work_item_of_the_owner(self, sara, project, monkeypatch, django_capture_on_commit_callbacks):
        calls = self.told(monkeypatch)
        person = User.objects.get(email="sara@example.com")
        give(person, "editor", {"project": project.id})
        task = {
            "title": "Choose a font",
            "notes": "Two <b>options</b>\nAsk Omar",
            "due_on": "2026-12-20",
            "priority": "high",
            "checklist": [{"text": "Arabic & Latin", "done": True}, {"text": "Licence", "done": False}],
            "repeat": rule("week"),
        }
        path = f"{sara('post', body=task).json()['id']}/move/"
        with django_capture_on_commit_callbacks(execute=True):
            moved = sara("post", path, {"project_id": str(project.id)})
        assert moved.status_code == 201
        item = Issue.objects.get(id=moved.json()["id"])
        assert moved.json() == {"id": str(item.id), "project_id": str(project.id), "sequence_id": item.sequence_id}
        assert (item.name, item.priority, str(item.target_date)) == ("Choose a font", "high", "2026-12-20")
        assert item.created_by == person
        assert list(IssueAssignee.objects.filter(issue=item).values_list("assignee", flat=True)) == [person.id]
        assert "<p>Two &lt;b&gt;options&lt;/b&gt;</p><p>Ask Omar</p>" in item.description_html
        assert 'data-checked="true"' in item.description_html and "Arabic &amp; Latin" in item.description_html
        assert 'data-checked="false"' in item.description_html
        assert titles(sara) == []
        assert calls == ["issue_activity", "issue_description_version_task", "model_activity"]
        assert sara("post", path, {"project_id": str(project.id)}).status_code == 404, "there is no second time"

    @pytest.mark.parametrize(("role", "expected"), [(None, 404), ("reader", 403)])
    def test_only_where_the_owner_can_add_work(self, sara, project, role, expected):
        if role:
            give(User.objects.get(email="sara@example.com"), role, {"project": project.id})
        path = f"{sara('post', body={'title': 'Choose a font'}).json()['id']}/move/"
        assert sara("post", path, {"project_id": str(project.id)}).status_code == expected
        assert titles(sara) == ["Choose a font"]
        assert not Issue.objects.exists()

    def test_a_finished_task_stays(self, sara, project):
        give(User.objects.get(email="sara@example.com"), "editor", {"project": project.id})
        path = f"{sara('post', body={'title': 'Choose a font', 'done': True}).json()['id']}/move/"
        assert sara("post", path, {"project_id": str(project.id)}).status_code == 422
        assert titles(sara) == ["Choose a font"]

    def test_not_the_task_of_another(self, sara, signed_in, project):
        omar = signed_in("omar")
        give(User.objects.get(email="omar@example.com"), "editor", {"project": project.id})
        path = f"{sara('post', body={'title': 'Choose a font'}).json()['id']}/move/"
        assert omar("post", path, {"project_id": str(project.id)}).status_code == 404
        assert titles(sara) == ["Choose a font"]
