# SPDX-License-Identifier: AGPL-3.0-only

"""Teams, and who may do what with them.

A team belongs to a department or, without one, to the organization. Except for `which` and `may_have`, each function
takes the `ch` of an open `changes.change` block and leaves the question who may do it to the view.
"""

from django.db.models import Q

from projectzero.core import audit
from projectzero.core.errors import Conflict, NotFound
from projectzero.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_GROUPS_MANAGE, ORGANIZATION
from projectzero.org import access, audience, people
from projectzero.org.access import limits, usage
from projectzero.org.models import Team, TeamMember

audit.register_action("team.created", "team")
audit.register_action("team.renamed", "team")
audit.register_action("team.moved", "team", keys=("department",))
audit.register_action("team.deleted", "team")
audit.register_action("team.member_added", "team", keys=("user_id",))
audit.register_action("team.member_removed", "team", keys=("user_id",))
audit.register_action("team.lead_added", "team", keys=("user_id",))
audit.register_action("team.lead_removed", "team", keys=("user_id",))
audit.register_action("team.asking_switched", "team", keys=("can_ask",))
# What teams were called before. Nothing writes these any more, and the log still has entries with them.
for was in ("created", "renamed", "deleted", "member_added", "member_removed"):
    audit.register_action(f"group.{was}", "group", keys=("user_id",))

SEE, CHOOSE_MEMBERS, MANAGE = "see", "choose members", "manage"


def which(user_id, may):
    """The teams that a person may SEE, CHOOSE_MEMBERS of and their leads, or MANAGE: name them, move them to another
    department and delete them. Nothing else says who may do what with a team.

    Org admins and the managers of its department may do everything, a lead chooses the members, and a member sees it.
    """
    if _manages_all(user_id):
        return Team.objects.all()
    found = Q(department__in=_departments(user_id))
    own = TeamMember.objects.filter(user=user_id)
    if may == CHOOSE_MEMBERS:
        found |= Q(id__in=own.filter(is_lead=True).values("team"))
    if may == SEE:
        found |= Q(id__in=own.values("team"))
    return Team.objects.filter(found)


def may_have(user_id, department_id):
    """Whether a person may put a team into this department, or among those of the organization with None."""
    return _manages_all(user_id) or department_id in _departments(user_id)


def _manages_all(user_id):
    return access.can(user_id, ORG_GROUPS_MANAGE, {ORGANIZATION: True})


def _departments(user_id):
    return [place[DEPARTMENT] for place in access.places_with(user_id, DEPT_MEMBERS_MANAGE)]


def member_ids(team_id):
    """The IDs of the active people in it. Nobody is in a team that is gone."""
    inside = TeamMember.objects.filter(team=team_id).values("user")
    return set(people.active().filter(id__in=inside).values_list("id", flat=True))


def create(ch, *, name_en="", name_ar="", department=None, can_ask=None):
    """Asking to join is on for a new team of a department and off for one of the organization, unless
    `can_ask` says otherwise."""
    can_ask = department is not None if can_ask is None else can_ask
    team = Team(name_en=name_en, name_ar=name_ar, department=department, can_ask=can_ask)
    _check_name(team)
    team.save()
    _record(ch, "team.created", team)
    return team


def update(ch, team, **values):
    """Its `name_en` and `name_ar`, its `department`, whether one may ask to join it, or all of them. Its members and
    its roles stay."""
    names, department_id, can_ask = (team.name_en, team.name_ar), team.department_id, team.can_ask
    for column, value in values.items():
        setattr(team, column, value)
    _check_name(team)
    team.save()
    if (team.name_en, team.name_ar) != names:
        _record(ch, "team.renamed", team)
    if team.department_id != department_id:
        _record(ch, "team.moved", team, before={"department": department_id}, after={"department": team.department_id})
    if team.can_ask != can_ask:
        _record(ch, "team.asking_switched", team, before={"can_ask": can_ask}, after={"can_ask": team.can_ask})


def delete(ch, team):
    if uses := usage.uses_of(team):
        raise Conflict("team_in_use", usage.shown_to(ch.actor.id, uses), message_key="teams.team_in_use")
    ch.affected_users |= set(team.members.values_list("user_id", flat=True))
    _record(ch, "team.deleted", team)
    audience.forget(team)
    team.delete()


def add_member(ch, team, user):
    if not team.members.filter(user=user).exists():
        limits.check_membership(ch.actor, team)
        TeamMember.objects.create(team=team, user=user)
        ch.affected_users.add(user.id)
        _record(ch, "team.member_added", team, after={"user_id": user.id})


def remove_member(ch, team, user):
    if TeamMember.objects.filter(team=team, user=user).delete()[0]:
        ch.affected_users.add(user.id)
        _record(ch, "team.member_removed", team, before={"user_id": user.id})


def set_lead(ch, team, user, is_lead):
    """Only a member leads a team. It may have several leads, or none."""
    if not (member := team.members.filter(user=user).first()):
        raise NotFound()
    if member.is_lead != is_lead:
        member.is_lead = is_lead
        member.save(update_fields=["is_lead", "updated_at"])
        action, when = ("team.lead_added", "after") if is_lead else ("team.lead_removed", "before")
        _record(ch, action, team, **{when: {"user_id": user.id}})


def _check_name(team):
    """Two teams of one department never have the same name, and neither have two of the organization. Changes wait for
    each other, so this is enough. Groups that had the same name before they became teams keep it."""
    others = Team.objects.filter(department=team.department_id).exclude(id=team.id)
    for column in ("name_en", "name_ar"):
        name = getattr(team, column)
        if name and others.filter(**{f"{column}__iexact": name}).exists():
            raise Conflict("name_taken", {"name": name}, message_key="teams.name_taken")


def _record(ch, action, team, **entry):
    ch.audit(action, target_id=team.id, department_id=team.department_id, **entry)
