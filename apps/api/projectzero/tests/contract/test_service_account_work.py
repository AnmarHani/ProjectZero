# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (imported pytest fixtures)

"""What a service account has set up and owns: it stops and goes on with the account, somebody hears when it fails, and
a token opens it only with a reason."""

from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.auto import health
from projectzero.auto.flow_models import FlowRun, Version
from projectzero.auto.models import Rule
from projectzero.forms.form_models import Form
from projectzero.ins.dashboard_models import Dashboard
from projectzero.items.import_models import TaskImport
from projectzero.items.meeting_models import Meeting
from projectzero.org import service_accounts as service
from projectzero.org.tokens.areas import AREAS
from projectzero.proj.report_models import OverviewView
from projectzero.proj.template_models import Schedule, Template
from projectzero.proj.tpl import schedules
from projectzero.tests import service_accounts
from projectzero.tests.contract.test_template_schedules import at, scheduled, today
from projectzero.tests.contract.test_templates_api import org, published  # noqa: F401
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import DraftIssue, IssueView, Notification, Page

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

AUTOMATES = ["project.read", "project.automation.manage"]


def state(row):
    row.refresh_from_db()
    return row.state, row.stopped_because if isinstance(row, Rule) else row.pause_reason


def told(user, kind):
    rows = Notification.objects.filter(receiver=user, data__pz__kind=kind).order_by("created_at")
    return [row.data["pz"]["text"] for row in rows]


def turn(by, account, way):
    answer = caller(by)("POST", f"service-accounts/{account.id}/{way}/")
    assert answer.status_code == 200, answer.content
    return answer.json()


# Automations


@pytest.fixture
def boss(office, make_user):
    """An org admin who has nothing to do with Website. Lina manages it."""
    user = make_user("nadia@office.example.com", display_name="Nadia")
    give(user, "admin", ORG)
    give(office.lina, "manager", {"project": office.web.id})
    return user


@pytest.fixture
def shop(office, boss):
    """Adam is responsible for it. He works in Website and sees no automations."""
    return service_accounts.make(office.adam, by=boss)


@pytest.fixture
def right(office, shop):
    return give(shop, AUTOMATES, {"project": office.web.id})


@pytest.fixture
def rule(office, shop, right):
    return Rule.objects.create(
        author=shop,
        project=office.web,
        name="Acknowledge orders",
        trigger={"kind": "created"},
        actions=[{"kind": "comment", "text": "Welcome"}],
        state="on",
    )


def test_its_automations_go_on_with_it(office, boss, shop, rule):
    by_hand = Rule.objects.create(
        author=shop, project=office.web, name="Old", trigger=rule.trigger, actions=rule.actions, state="paused",
        stopped_because="by_hand",
    )  # fmt: skip
    assert "not_started" not in turn(boss, shop, "pause")
    health.check_inactive_owners()
    assert state(rule) == ("paused", "account_paused")
    [text] = told(office.lina, "auto.rule_needs_owner")
    assert "goes on when the account does" in text
    assert turn(boss, shop, "resume")["not_started"] == []
    assert state(rule) == ("on", None) and rule.author == shop
    assert state(by_hand) == ("paused", "by_hand")


def test_one_that_cannot_go_on_is_named_to_those_who_may_see_it(office, boss, shop, rule, right):
    turn(boss, shop, "pause")
    health.check_inactive_owners()
    take(right)
    assert turn(boss, shop, "resume")["not_started"] == [{"kind": "automation", "id": None, "name": None}]
    assert state(rule) == ("paused", "author_gone")
    assert "needs a new owner" in told(office.lina, "auto.rule_needs_owner")[-1]

    turn(boss, shop, "pause")
    Rule.objects.update(stopped_because="account_paused")
    give(boss, "manager", {"project": office.web.id})
    named = {"kind": "automation", "id": str(rule.id), "name": "Acknowledge orders"}
    assert turn(boss, shop, "resume")["not_started"] == [named]


def test_somebody_hears_when_its_automation_stops(office, boss, shop, rule):
    """Whoever is responsible, if they may see it, and otherwise who manages the place."""
    Rule.objects.update(consecutive_failures=health.LIMIT - 1)
    rule.refresh_from_db()
    health.record(rule, "failed", "run_failed")
    assert state(rule) == ("off", "failures")
    assert (len(told(office.lina, "auto.rule_stopped")), told(office.adam, "auto.rule_stopped")) == (1, [])
    give(office.adam, "manager", {"project": office.web.id})
    health.record(rule, "stopped", "chain_too_long")
    assert (len(told(office.adam, "auto.chain_stopped")), told(office.lina, "auto.chain_stopped")) == (1, [])


# Repeating work. Omar manages Intranet, and Adam is an org admin.


@pytest.fixture
def repeating(org):
    """Of an account that Zaid is responsible for, who may open nothing."""
    account = service_accounts.make(org.Zaid, by=org.Adam)
    given = give(account, "editor", {"project": org.intranet.id})
    made = scheduled(org, published(org), repeat={"unit": "day", "every": 1})
    Template.objects.update(owner=account)
    Schedule.objects.update(owner=account)
    return account, given, Schedule.objects.get(id=made["id"])


def test_its_schedules_go_on_with_it(org, repeating):
    account, _, schedule = repeating
    turn(org.Adam, account, "pause")
    schedules.tick(at(today()))
    assert state(schedule) == ("paused", "account_paused")
    assert len(told(org.Omar, "template.schedule_paused")) == 1
    Schedule.objects.update(next_start_on=today() - timedelta(days=5))
    assert turn(org.Adam, account, "resume")["not_started"] == []
    assert state(schedule) == ("on", "")
    assert schedule.next_start_on == today(), "what it missed is not made"


def test_a_schedule_that_cannot_go_on(org, repeating):
    account, given, schedule = repeating
    turn(org.Adam, account, "pause")
    schedules.tick(at(today()))
    take(given)
    left = turn(org.Adam, account, "resume")["not_started"]
    assert [row["kind"] for row in left] == ["schedule"]
    assert state(schedule) == ("paused", "cannot_create")
    assert len(told(org.Omar, "template.schedule_paused")) == 2


def test_somebody_hears_when_its_schedule_fails(org, repeating):
    schedule = repeating[2]
    schedules._failed(schedule, today(), "Something is missing.")
    assert told(org.Zaid, "template.schedule_failed") == [], "he may not know the project"
    assert len(told(org.Omar, "template.schedule_failed")) == 1
    give(org.Zaid, "reader", {"project": org.intranet.id})
    schedules._failed(schedule, today(), "Something is missing.")
    assert len(told(org.Zaid, "template.schedule_failed")) == 1


# What it owns


def test_what_it_owns_is_known_by_area(office, shop, right):
    workspace, now = office.workspace, timezone.now()
    times = {"starts_at": now, "ends_at": now + timedelta(hours=1)}
    here = {"workspace": workspace, "project": office.web}
    assert not service.owns(shop.id, AREAS)

    def run():
        rule = Rule.objects.create(author=shop, project=office.web, name="x", trigger={}, actions=[])
        version = Version.objects.create(rule=rule, number=1, name="x", graph={}, author=shop)
        return FlowRun.objects.create(rule=rule, version=version, author=shop, source="test", trigger_node="a")

    makes = [
        ("work", lambda: IssueView.objects.create(**here, name="x", query={}, access=0, owned_by=shop)),
        ("work", lambda: DraftIssue.objects.create(workspace=workspace, name="x", created_by=shop)),
        ("work", lambda: OverviewView.objects.create(user=shop, name="x")),
        ("docs", lambda: Page.objects.create(workspace=workspace, name="x", access=1, owned_by=shop)),
        ("forms", lambda: Form.objects.create(owner=shop, name="x")),
        ("dashboards", lambda: Dashboard.objects.create(owner=shop, name_en="x")),
        ("automations", run),
        ("templates", lambda: Template.objects.create(owner=shop, kind="work_item", name_en="x")),
        ("templates", lambda: TaskImport.objects.create(project=office.web, person=shop)),
        ("meetings", lambda: Meeting.objects.create(owner=shop, is_personal=True, **times)),
    ]
    for area, make in makes:
        row = make()
        if type(row) is DraftIssue:  # Plane takes the person of the request.
            DraftIssue.objects.filter(id=row.id).update(created_by=shop)
        assert [each for each in AREAS if service.owns(shop.id, [each])] == [area], type(row).__name__
        type(row).objects.filter(id=row.id).delete()


def test_a_form_opens_only_with_a_reason(office, boss, shop):
    """Its answers are for its owner, and no admin reads them."""
    form = Form.objects.create(owner=shop, name="Complaints")
    tokens = f"service-accounts/{shop.id}/tokens/"
    body = {"name": "x", "areas": {"forms": "read"}, "places": None, "expires_at": None}
    assert caller(boss)("GET", f"forms/{form.id}/answers/").status_code == 404
    assert refusal(caller(boss)("POST", tokens, body)) == (422, "reason_required")
    assert caller(boss)("POST", tokens, body | {"areas": {"work": "read"}}).status_code == 201
    assert caller(boss)("POST", tokens, body | {"reason": "A complaint is lost"}).status_code == 201
