# SPDX-License-Identifier: AGPL-3.0-only

from threading import Thread

import pytest
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict
from projectzero.core.models import OrgSettings
from projectzero.org import access, changes, people
from projectzero.org.models import Person
from projectzero.org.workspace import system_owner, the_workspace
from plane.db.models import User, Workspace, WorkspaceMember

pytestmark = [pytest.mark.unit, pytest.mark.django_db]


@pytest.fixture
def staff(make_user):
    return [make_user(f"{name}@example.com", first_name=name) for name in ("ann", "ben", "cem")]


def manage(user, manager, actor=None):
    with changes.change(actor or user) as ch:
        people.set_manager(ch, Person.objects.get(user=user), manager)
        return ch


def bootstrap(**options):
    call_command("pz_bootstrap", **{"name": "Northwind", "slug": "northwind", **options})


class TestBootstrap:
    def test_creates_the_workspace_once(self):
        bootstrap(org_admin="Sara@Example.com")
        first = the_workspace()
        bootstrap(org_admin="sara@example.com", name="Other", slug="other")
        call_command("pz_bootstrap")
        assert (the_workspace(), the_workspace().name) == (first, "Northwind")
        assert OrgSettings.objects.count() == 1
        assert User.objects.filter(is_bot=False).values_list("email", flat=True).get() == "sara@example.com"

    @pytest.mark.feature("access")
    def test_names_the_first_org_admin(self, make_user):
        sara = make_user("sara@example.com")
        for _ in range(2):
            bootstrap(org_admin="sara@example.com")
        assert access.can(sara.id, "org.access.manage", {"organization": True})
        entry = AuditEntry.objects.get()
        assert (entry.action, entry.actor_id, entry.reason) == ("grant.created", system_owner().id, "bootstrap")
        make_user("gone@example.com", is_active=False)
        with pytest.raises(CommandError, match="switched off"):
            bootstrap(org_admin="gone@example.com")

    def test_the_owner_can_do_nothing(self):
        bootstrap()
        owner = system_owner()
        assert not owner.is_active and not owner.has_usable_password()
        assert owner.pz_person.deactivated_at
        assert not WorkspaceMember.objects.filter(member=owner).exists()

    def test_takes_over_a_workspace_that_a_person_owns(self, workspace):
        person = workspace.owner
        bootstrap()
        assert system_owner() != person
        person.delete()
        assert the_workspace() == workspace

    def test_refuses_two_workspaces_and_a_missing_or_wrong_name(self, workspace):
        Workspace.objects.create(name="Second", slug="second", owner=workspace.owner)
        with pytest.raises(CommandError, match="more than one"):
            bootstrap()
        Workspace.objects.all().delete()
        with pytest.raises(CommandError, match="--name"):
            call_command("pz_bootstrap")
        with pytest.raises(CommandError, match="valid"):
            bootstrap(slug="two words")


@pytest.mark.feature("people")
class TestManager:
    def test_is_recorded_by_id_and_once(self, staff):
        ann, ben, cem = staff
        ch = manage(ann, ben, actor=cem)
        manage(ann, ben, actor=cem)
        entry = AuditEntry.objects.get()
        assert (entry.action, entry.actor_id, entry.target_id) == ("person.manager_changed", cem.id, str(ann.id))
        assert (entry.before, entry.after) == ({"manager_id": None}, {"manager_id": str(ben.id)})
        assert ch.affected_users == {ann.id, ben.id}
        manage(ann, None)
        assert Person.objects.get(user=ann).manager is None

    def test_never_comes_round_to_the_same_person(self, staff):
        ann, ben, cem = staff
        manage(ann, ben)
        manage(ben, cem)
        for user, manager in [(ann, ann), (ben, ann), (cem, ann)]:
            with pytest.raises(Conflict) as refused:
                manage(user, manager)
            assert refused.value.code == "manager_loop"
        assert Person.objects.get(user=cem).manager is None

    def test_is_gone_when_the_manager_is_deleted(self, staff):
        ann, ben, _ = staff
        manage(ann, ben)
        ben.delete()
        assert Person.objects.get(user=ann).manager is None

    @pytest.mark.django_db(transaction=True)
    def test_two_changes_at_once_make_no_loop(self, staff):
        ann, ben, _ = staff
        outcome = []

        def other():
            try:
                manage(ben, ann)
            except Conflict as error:
                outcome.append(error.code)
            finally:
                connection.close()

        thread = Thread(target=other)
        with changes.change(ann) as ch:
            people.set_manager(ch, Person.objects.get(user=ann), ben)
            thread.start()
            thread.join(0.5)
            assert thread.is_alive(), "the second change did not wait"
        thread.join(10)
        assert outcome == ["manager_loop"]


class TestChange:
    def test_everyone_has_a_record(self, make_user):
        assert make_user("ann@example.com").pz_person.deactivated_at is None
        assert make_user("ben@example.com", is_active=False).pz_person.deactivated_at

    def test_is_the_only_way_to_write(self, staff):
        ann, ben, _ = staff
        for write in (
            ann.pz_person.save,
            ann.pz_person.delete,
            lambda: Person.objects.update(manager=ben),
            lambda: Person.objects.filter(user=ann).delete(),
            lambda: Person.objects.bulk_create([Person(user=ann)]),
            lambda: Person.objects.bulk_update([ann.pz_person], ["manager"]),
        ):
            with pytest.raises(RuntimeError, match="changes.change"):
                write()

    def test_the_database_refuses_a_person_as_their_own_manager(self, staff):
        with changes.automatic(), transaction.atomic(), pytest.raises(IntegrityError):
            Person.objects.filter(user=staff[0]).update(manager=staff[0])

    def test_what_follows_from_it_can_undo_it(self, staff, monkeypatch):
        ann, ben, _ = staff
        seen = []

        def refuse(ch):
            seen.append(ch.affected_users)
            raise Conflict()

        monkeypatch.setattr(changes, "_before_commit", [refuse])
        with pytest.raises(Conflict):
            manage(ann, ben)
        assert seen == [{ann.id, ben.id}]
        assert Person.objects.get(user=ann).manager is None
        assert not AuditEntry.objects.exists()

    def test_is_not_opened_twice(self, staff):
        with changes.change(staff[0]):
            with pytest.raises(RuntimeError, match="already open"):
                manage(*staff[:2])
