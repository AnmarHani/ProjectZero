# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from projectzero.core import audit
from projectzero.core.errors import Conflict
from projectzero.core.models import OrgSettings
from projectzero.org import changes
from projectzero.org.models import Person, ServiceAccount
from plane.db.models import User

audit.register_action("person.manager_changed", "person", keys=("manager_id",))


def active():
    """Everyone who works here. Accounts through which Plane or the system acts are not people."""
    return User.objects.filter(is_active=True, is_bot=False)


def with_service_accounts(also_closed=False):
    """Everyone who may hold access: the people, and the service accounts that are neither paused nor deleted. A list
    or a count of people is made from `active`."""
    found = User.objects.filter(Q(is_bot=False) | Q(id__in=ServiceAccount.objects.values("user")))
    return found if also_closed else found.filter(is_active=True)


@receiver(post_save, sender=User, dispatch_uid="pz_create_person")
def create_person(instance, created, raw=False, **kwargs):
    if created and not raw:
        with changes.automatic():
            Person.objects.create(user=instance, deactivated_at=None if instance.is_active else timezone.now())


def confirm_timezone(user_id):
    """Run inside the profile update. Order it with moves of the organization, even for the same time zone."""
    OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
    with changes.automatic():
        Person.objects.filter(user_id=user_id, timezone_chosen=False).update(timezone_chosen=True)


def personal_timezones():
    return Person.objects.filter(timezone_chosen=True).values("user_id")


def set_manager(ch, person, manager):
    """`manager` is a user or None."""
    before, after = person.manager_id, manager and manager.id
    if before == after:
        return
    # Changes wait for each other, so nobody else changes a manager on the way up.
    above = after
    while above:
        if above == person.user_id:
            raise Conflict("manager_loop", message_key="people.manager_loop")
        above = Person.objects.values_list("manager_id", flat=True).get(user_id=above)

    person.manager = manager
    person.save(update_fields=["manager", "updated_at"])
    ch.affected_users |= {person.user_id, before, after} - {None}
    ch.audit(
        "person.manager_changed",
        target_id=person.user_id,
        before={"manager_id": before},
        after={"manager_id": after},
    )
