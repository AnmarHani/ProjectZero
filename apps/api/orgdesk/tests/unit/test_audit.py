# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from crum import impersonate, set_current_request
from django.db import IntegrityError, connection, transaction
from django.test import RequestFactory

from orgdesk.core import audit
from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import Invalid

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-06")]


@pytest.fixture(autouse=True)
def actions(monkeypatch):
    monkeypatch.setattr(audit, "ACTIONS", {})
    audit.register_action("relay.changed", "settings", keys=("host", "password"), secret_keys=("password",))
    audit.register_action("item.opened", "work_item", reason_required=True)


def test_an_entry_says_who_what_and_from_where(make_user):
    sara = make_user("sara@example.com", first_name="Sara", last_name="Haddad", display_name="Sara H.")
    request = RequestFactory().get("/", HTTP_USER_AGENT="Firefox " + "x" * 400)
    request.od_client_ip = "203.0.113.9"
    set_current_request(request)
    try:
        audit.record("relay.changed", actor=sara, target_id=7, before={"host": "old"}, after={"host": "new"})
    finally:
        set_current_request(None)
    entry = AuditEntry.objects.get()
    assert (entry.actor_id, entry.actor_name, entry.ip) == (sara.id, "Sara H.", "203.0.113.9")
    assert (entry.action, entry.target_type, entry.target_id) == ("relay.changed", "settings", "7")
    assert (entry.before, entry.after) == ({"host": "old"}, {"host": "new"})
    assert entry.user_agent.startswith("Firefox") and len(entry.user_agent) == 255


def test_an_automation_rule_has_no_person_and_a_person_without_a_name_is_still_named(make_user):
    audit.record("relay.changed", actor=None, rule_id="11111111-1111-4111-8111-111111111111")
    person = make_user("sara@example.com")
    with impersonate(person):
        audit.record("relay.changed", actor=person)
    rule, unnamed = AuditEntry.objects.order_by("id")
    assert (rule.actor_id, rule.actor_name, rule.ip) == (None, "", None)
    assert unnamed.actor_name in {person.display_name, person.email} - {""}


@pytest.mark.fr("FR-06.7")
def test_only_registered_keys_are_kept_and_never_a_secret():
    audit.record("relay.changed", actor=None, after={"host": "h", "password": "hunter2", "title": "Salary"})
    assert AuditEntry.objects.get().after == {"host": "h"}


@pytest.mark.fr("FR-06.4")
@pytest.mark.parametrize("reason", [None, "", "  "])
def test_a_reason_is_asked_for_where_it_is_needed(reason):
    with pytest.raises(Invalid) as error:
        audit.record("item.opened", actor=None, reason=reason)
    assert error.value.code == "reason_required"
    assert not AuditEntry.objects.exists()


def test_an_unknown_action_is_refused():
    with pytest.raises(KeyError):
        audit.record("relay.chnaged", actor=None)
    with pytest.raises(ValueError, match="already"):
        audit.register_action("relay.changed", "settings")


@pytest.mark.fr("FR-29.2")
def test_nothing_about_a_personal_task_can_be_recorded():
    with pytest.raises(ValueError, match="personal task"):
        audit.register_action("reminder.failed", "personal_task")
    with pytest.raises(KeyError):
        audit.record("reminder.failed", actor=None)
    assert not AuditEntry.objects.exists()


@pytest.mark.fr("FR-06.5")
def test_an_entry_is_never_changed_or_deleted():
    entry = audit.record("relay.changed", actor=None)
    for change in (entry.save, entry.delete):
        with pytest.raises(TypeError):
            change()
    for change in (
        lambda: AuditEntry.objects.update(action="x"),
        lambda: AuditEntry.objects.all().delete(),
        lambda: run("UPDATE od_core_audit SET action = 'x'"),
        lambda: run("DELETE FROM od_core_audit"),
    ):
        with pytest.raises(IntegrityError, match="Guard G5"), transaction.atomic():
            change()
    assert AuditEntry.objects.get().action == "relay.changed"


def test_only_the_purge_setting_lifts_the_guard():
    audit.record("relay.changed", actor=None)
    run("SET LOCAL orgdesk.purge = 'on'")
    AuditEntry.objects.all().delete()
    assert not AuditEntry.objects.exists()
    run("SET LOCAL orgdesk.purge = ''")


def run(sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)


@pytest.mark.django_db(transaction=True)
def test_the_change_and_its_entry_belong_to_one_transaction():
    with pytest.raises(transaction.TransactionManagementError):
        audit.record("relay.changed", actor=None)
