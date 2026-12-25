# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Refused
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import access, changes, invitations, roles
from projectzero.org.access import ownership
from projectzero.org.guards import apply_sql, revert_sql
from projectzero.org.models import AudienceEntry, Department, DepartmentMember, Grant, Role, Team, TeamMember
from projectzero.tests.desk import caller, desk, person, refusal, send  # noqa: F401
from projectzero.tests.give import EVERYONE, ORG, give
from projectzero.tests.office import make_project
from plane.db.models import Issue, Notification, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]
TRANSFER = "org/owner/transfer/"
MANAGE = "org.admins.manage"


@pytest.fixture
def office(workspace, make_user):
    owner, admin, member = (make_user(f"{name}@example.com", display_name=name) for name in ("Noor", "Huda", "Sara2"))
    first = give(owner, "owner", ORG)
    other = give(admin, "admin", ORG)
    return SimpleNamespace(owner=owner, admin=admin, member=member, first=first, other=other)


def answer(user):
    return {"user_id": str(user.id), "confirm": True}


def grant(role, user):
    return {"place": ORG, "audience": [person(user)], "role": str(roles.builtin(role).id)}


def test_upgrade_and_downgrade_keep_other_admins_and_skip_inactive_people(workspace, make_user):
    gone = make_user("gone@example.com", is_active=False)
    first, second = make_user("first@example.com"), make_user("second@example.com")
    with connection.schema_editor() as editor:
        revert_sql(editor, "owner")
        give(gone, "admin", ORG)
        give(first, "admin", ORG)
        give([person(first), person(second)], "admin", ORG)
        apply_sql(editor, "owner")
        assert ownership.current_id() == first.id
        assert access.holders(MANAGE, ORG) == {first.id}
        assert access.holders("org.access.manage", ORG) == {first.id, second.id}
        assert not Grant.objects.filter(role__key="admin", revoked_at=None, audience__entries__user=first).exists()
        revert_sql(editor, "owner")
        assert not Role.objects.filter(key="owner").exists()
        assert access.holders("org.access.manage", ORG) == {first.id, second.id}
        apply_sql(editor, "owner")


@pytest.mark.parametrize("tie", [False, True])
def test_legacy_groups_freeze_at_upgrade_and_direct_grant_wins_a_tie(workspace, make_user, tie):
    """The earliest membership wins inside the oldest grant, even when the account was made later."""
    named, later, first, newcomer = (make_user(f"member{n}@example.com") for n in range(4))
    gone = make_user("gone@example.com", is_active=False)
    with connection.schema_editor() as editor, changes.automatic():
        revert_sql(editor, "owner")
        team = Team.objects.create(name_en="Team")
        dept = Department.objects.create(name_en="Office", code="OPS")
        earlier = TeamMember.objects.create(team=team, user=first)
        TeamMember.objects.filter(id=earlier.pk).update(created_at=timezone.now() - timedelta(days=2))
        TeamMember.objects.create(team=team, user=later)
        DepartmentMember.objects.create(department=dept, user=later)
        old = [{"kind": "team", "id": team.pk}, {"kind": "department", "id": dept.pk}, person(gone)]
        shared = give(old, "reader", ORG)
        group = give(old, "admin", ORG)
        assert group.audience_id == shared.audience_id
        direct = give(named, "admin", ORG)
        Grant.objects.filter(id=direct.pk).update(created_at=group.created_at + timedelta(days=0 if tie else 1))
        apply_sql(editor, "owner")

        assert ownership.current_id() == (named.id if tie else first.id)
        assert access.holders("org.access.manage", ORG) == {named.id, first.id, later.id}
        admin_entries = AudienceEntry.objects.filter(
            audience__grants__role__key="admin", audience__grants__revoked_at=None
        )
        assert not admin_entries.exclude(kind="person").exists()
        assert admin_entries.filter(user=gone).exists()
        TeamMember.objects.create(team=team, user=newcomer)
        assert not access.can(newcomer.id, "org.access.manage", ORG)
        assert shared.audience_id == Grant.objects.get(pk=shared.pk).audience_id
        assert shared.audience.entries.filter(team=team).exists()
        revert_sql(editor, "owner")
        assert access.holders("org.access.manage", ORG) == {named.id, first.id, later.id}


def test_legacy_everyone_grant_does_not_make_future_people_admins(workspace, make_user):
    with connection.schema_editor() as editor:
        revert_sql(editor, "owner")
        active = make_user("active@example.com")
        give([EVERYONE], "admin", ORG)
        before = access.holders("org.access.manage", ORG)
        apply_sql(editor, "owner")
        assert active.id in before and ownership.current_id() in before
        after = make_user("new@example.com")
        assert access.holders("org.access.manage", ORG) == before
        assert not access.can(after.id, "org.access.manage", ORG)


def test_no_eligible_admin_needs_an_explicit_recovery_and_rollback_keeps_field_private(workspace, make_user):
    target = make_user("active@example.com")
    gone = make_user("gone@example.com", is_active=False)
    with connection.schema_editor() as editor:
        revert_sql(editor, "owner")
        give(gone, "admin", ORG)
        apply_sql(editor, "owner")
        assert ownership.current_id() is None
        with pytest.raises(CommandError):
            call_command("pz_transfer_owner", gone.email)
        call_command("pz_transfer_owner", target.email)
        assert ownership.current_id() == target.id
        role = roles.builtin("owner")
        field = Field.objects.create(scope_type="organization", type="text", name_en="Restricted")
        FieldRole.objects.create(field=field, role=role, can_view=True)
        revert_sql(editor, "owner")
        assert FieldRole.objects.filter(field=field, role=role, can_view=True).exists()
        assert not roles.builtin("owner").permissions
        apply_sql(editor, "owner")
        assert ownership.current_id() == target.id and roles.builtin("owner").pk == role.pk
        assert AuditEntry.objects.filter(action=ownership.TRANSFERRED, actor_id=None).count() == 1


def test_setup_is_idempotent_and_never_recovers_ownership_implicitly(make_user):
    first = make_user("first@example.com")
    next_person = make_user("second@example.com")
    call_command("pz_bootstrap", name="Office", slug="office", org_admin=first.email)
    call_command("pz_bootstrap", org_admin=first.email)
    call_command("pz_bootstrap", org_admin=next_person.email)
    assert ownership.current_id() == first.id
    assert not access.can(next_person.id, "org.access.manage", ORG)
    assert caller(first)("POST", TRANSFER, answer(next_person)).status_code == 200
    call_command("pz_bootstrap", org_admin=first.email)
    assert ownership.current_id() == next_person.id


def test_database_rejects_second_owner_unowned_organization_and_owner_deactivation(office):
    with pytest.raises(IntegrityError), transaction.atomic():
        give(office.member, "owner", ORG)
    with pytest.raises(IntegrityError), transaction.atomic(), changes.automatic():
        Grant.objects.filter(id=office.first.id).update(revoked_at=timezone.now())
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS pz_owner_remains IMMEDIATE")
    with pytest.raises(IntegrityError), transaction.atomic(), changes.automatic():
        AudienceEntry.objects.create(audience=office.first.audience, kind="person", user=office.member)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=office.owner.id).update(is_active=False)
    with pytest.raises(IntegrityError), transaction.atomic(), changes.automatic():
        Role.objects.create(name_en="Extra", permissions=[MANAGE])
    deactivate = caller(office.admin)("POST", f"people/{office.owner.id}/deactivate/", {"confirm": True})
    assert refusal(deactivate) == (409, "owner_active")
    assert ownership.current_id() == office.owner.id


def test_database_rejects_everyone_and_inactive_owner(make_user):
    for who in ([EVERYONE], make_user("gone@example.com", is_active=False)):
        with pytest.raises(IntegrityError), transaction.atomic():
            give(who, "owner", ORG)


def test_only_owner_can_change_admin_and_no_one_can_grant_ownership(office):
    admin, owner = caller(office.admin), caller(office.owner)
    mine = f"grants/{office.other.id}/"
    first = f"grants/{office.first.id}/"
    for call in (admin, owner):
        assert call("POST", "grants/", grant("owner", office.member)).status_code == 403
        assert call("DELETE", first).status_code == 403
        assert call("PATCH", first, grant("reader", office.owner)).status_code == 403
        assert call("PATCH", mine, grant("owner", office.admin)).status_code == 403
        new = call("POST", "roles/", {"name": {"en": "Extra"}, "permissions": [MANAGE]})
        assert refusal(new) == (422, "wrong_permission")
    assert admin("POST", "grants/", grant("admin", office.member)).status_code == 403
    assert admin("DELETE", mine).status_code == 403
    assert admin("PATCH", mine, grant("reader", office.admin)).status_code == 403
    path = "grants/?place=" + json.dumps(ORG)
    rows = admin("GET", path).json()
    assert not {"owner", "admin"} & {role["key"] for role in rows["roles"]}
    assert all(not grant["can_change"] for grant in rows["results"])
    rows = owner("GET", path).json()
    assert {grant["role"]["key"]: grant["can_change"] for grant in rows["results"]} == {"owner": False, "admin": True}
    new = owner("POST", "grants/", grant("admin", office.member))
    assert new.status_code == 201
    assert owner("DELETE", f"grants/{new.json()['id']}/").status_code == 204


def test_transfer_requires_the_owner_confirmation_and_an_active_different_person(office, make_user):
    post = caller(office.owner)
    body = answer(office.member)
    for who in (office.admin, office.member):
        assert caller(who)("POST", TRANSFER, body).status_code == 403
    for value in (False, 1, "yes", None):
        assert post("POST", TRANSFER, body | {"confirm": value}).status_code == 422
    assert post("POST", TRANSFER, {"user_id": str(office.member.id)}).status_code == 422
    assert post("POST", TRANSFER, body, **{"X-PZ-AI-Assisted": "1"}).status_code == 400
    assert post("POST", TRANSFER, answer(office.owner)).status_code == 409
    assert post("POST", TRANSFER, answer(make_user("gone@example.com", is_active=False))).status_code == 404
    assert ownership.current_id() == office.owner.id
    assert not AuditEntry.objects.filter(action=ownership.TRANSFERRED).exists()


def test_transfer_records_and_notifies_once_and_recovery_restores_the_previous_owner(office):
    response = caller(office.owner)("POST", TRANSFER, answer(office.member) | {"reason": "My last day"})
    assert response.status_code == 200, response.content
    assert response.json() == {"owner_id": str(office.member.id), "previous_owner_id": str(office.owner.id)}
    assert access.holders(MANAGE, ORG) == {office.member.id}
    assert access.holders("org.access.manage", ORG) == {office.member.id, office.owner.id, office.admin.id}
    assert caller(office.owner)("POST", TRANSFER, answer(office.admin)).status_code == 403
    log = AuditEntry.objects.get(action=ownership.TRANSFERRED)
    assert (log.actor_id, log.reason) == (office.owner.id, "My last day")
    assert log.before == {"owner": str(office.owner.id)} and log.after == {"owner": str(office.member.id)}
    rows = Notification.objects.filter(data__pz__kind=ownership.TRANSFERRED)
    assert rows.count() == 3
    assert set(rows.values_list("receiver_id", flat=True)) == {office.owner.id, office.admin.id, office.member.id}
    with pytest.raises(CommandError):
        call_command("pz_transfer_owner", "missing@example.com")
    call_command("pz_transfer_owner", office.owner.email.upper())
    assert access.holders(MANAGE, ORG) == {office.owner.id}
    assert not Grant.objects.filter(role__key="admin", revoked_at=None, audience__entries__user=office.owner).exists()
    assert AuditEntry.objects.filter(action=ownership.TRANSFERRED, actor_id=None, reason="pz_transfer_owner").exists()


def test_transfer_rolls_back_on_error_and_preserves_the_others_in_a_shared_grant(office, monkeypatch):
    give([person(office.admin), person(office.member)], "admin", ORG)

    def unavailable(*args, **kwargs):
        raise RuntimeError("Unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(ownership.notify, "send", unavailable)
        with pytest.raises(RuntimeError, match="Unavailable"):
            ownership.transfer(office.owner, office.admin.id)
    assert ownership.current_id() == office.owner.id
    assert not AuditEntry.objects.filter(action=ownership.TRANSFERRED).exists()
    ownership.transfer(office.owner, office.admin.id)
    assert access.holders(MANAGE, ORG) == {office.admin.id}
    assert access.can(office.member.id, "org.access.manage", ORG)


@pytest.mark.feature("access")
def test_owner_and_admin_do_not_open_private_content(office, desk, workspace):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    issue = Issue.objects.create(project=make_project(workspace, "Private", "HUSH"), name="Private item")
    for who in (office.admin, office.owner):
        assert not access.can_open(who.id, issue.id)
        assert not access.can_open(who.id, request.pk)
        assert caller(who)("GET", f"requests/{request.pk}/").status_code == 404


def test_invitation_cannot_bypass_governance_or_outlive_the_inviters_authority(office, make_user):
    email = "invited@example.com"

    def invite(actor, role):
        with changes.change(actor) as ch:
            invitations.invite(ch, email, {"grants": [{"role": roles.builtin(role), "place": ORG}]})

    with pytest.raises(Refused):
        invite(office.owner, "owner")
    with pytest.raises(Refused):
        invite(office.admin, "admin")
    invite(office.owner, "admin")
    ownership.transfer(office.owner, office.member.pk)
    recipient = make_user(email)
    invitations.on_sign_in(recipient, False, None)
    assert not access.can(recipient.id, "org.access.manage", ORG)
    assert AuditEntry.objects.get(action="invitation.accepted").after["left_out"]
