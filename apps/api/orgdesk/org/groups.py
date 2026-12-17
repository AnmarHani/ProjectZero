# SPDX-License-Identifier: AGPL-3.0-only

"""Each function takes the `ch` of an open `changes.change` block."""

from orgdesk.core import audit
from orgdesk.core.errors import Conflict
from orgdesk.org import audience, people
from orgdesk.org.access import limits, usage
from orgdesk.org.models import Group, GroupMember

audit.register_action("group.created", "group")
audit.register_action("group.renamed", "group")
audit.register_action("group.deleted", "group")
audit.register_action("group.member_added", "group", keys=("user_id",))
audit.register_action("group.member_removed", "group", keys=("user_id",))


def member_ids(group_id):
    """The IDs of the active people in it. Nobody is in a group that is gone."""
    inside = GroupMember.objects.filter(group=group_id).values("user")
    return set(people.active().filter(id__in=inside).values_list("id", flat=True))


def create(ch, *, name_en="", name_ar=""):
    group = Group.objects.create(name_en=name_en, name_ar=name_ar)
    ch.audit("group.created", target_id=group.id)
    return group


def rename(ch, group, *, name_en="", name_ar=""):
    group.name_en, group.name_ar = name_en, name_ar
    group.save(update_fields=["name_en", "name_ar", "updated_at"])
    ch.audit("group.renamed", target_id=group.id)


def delete(ch, group):
    if uses := usage.uses_of(group):
        raise Conflict("group_in_use", usage.shown_to(ch.actor.id, uses), message_key="groups.group_in_use")
    ch.affected_users |= set(group.members.values_list("user_id", flat=True))
    ch.audit("group.deleted", target_id=group.id)
    audience.forget(group)
    group.delete()


def add_member(ch, group, user):
    if not group.members.filter(user=user).exists():
        limits.check_membership(ch.actor, group)
        GroupMember.objects.create(group=group, user=user)
        ch.affected_users.add(user.id)
        ch.audit("group.member_added", target_id=group.id, after={"user_id": user.id})


def remove_member(ch, group, user):
    if GroupMember.objects.filter(group=group, user=user).delete()[0]:
        ch.affected_users.add(user.id)
        ch.audit("group.member_removed", target_id=group.id, before={"user_id": user.id})
