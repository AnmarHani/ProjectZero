# SPDX-License-Identifier: AGPL-3.0-only

"""The approval steps of a request type, in order. They are part of its draft and its versions."""

from functools import reduce
from operator import or_

from django.db.models import Q

from projectzero.core import hooks, i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import DEPARTMENT
from projectzero.org import people
from projectzero.org.access import reach, usage
from projectzero.org.models import Department, Team, TeamMember
from projectzero.org.views.members import MEMBER_COUNT
from projectzero.req.models import RequestType

MOST_STEPS, MOST_APPROVERS = 10, 50
RULES = ("all", "any")
# Who they are depends on the request: the manager of the requester, or of the department that is asked.
ROLES = ("requester_manager", "department_manager")


def normalized(step):
    """Read old versions without changing them. Their escalation was never consent to hand over."""
    step = dict(step)
    previous = step.pop("escalate_after", None)
    step.pop("remind_after", None)
    if "target" not in step and previous:
        step["target"] = previous if isinstance(previous, dict) else {"minutes": previous}
        step["hand_over"] = False
    return {"alternative": [], "target": None, "hand_over": False, **step}


def draft_with_steps(draft, *, validate=False):
    steps = [normalized(step) for step in draft["chain"]["steps"]]
    if validate:
        for step in steps:
            if step["hand_over"] and not step["target"]:
                raise Invalid(
                    "hand_over_needs_target",
                    {"problems": [{"key": step["key"], "code": "hand_over_needs_target"}]},
                    message_key="approvals.hand_over_needs_target",
                )
    return {**draft, "chain": {**draft["chain"], "steps": steps}}


def _lines(step):
    return [*step["approvers"], *step.get("alternative", [])]


def missing(steps):
    """What keeps the steps from being published, as a code and the key of the step."""
    there = {
        "person": {str(id) for id in people.active().filter(id__in=_ids(steps, "person")).values_list("id", flat=True)},
        "team": {str(id) for id in Team.objects.filter(id__in=_ids(steps, "team")).values_list("id", flat=True)},
    }
    for step in steps:
        if not any(text.strip() for text in step["name"].values()):
            yield {"code": "step_without_name", "key": step["key"]}
        if not step["approvers"]:
            yield {"code": "step_without_approver", "key": step["key"]}
        if any(one["kind"] in there and one["id"] not in there[one["kind"]] for one in _lines(step)):
            yield {"code": "approver_gone", "key": step["key"]}


def as_written(steps, department):
    """The steps as whoever sends a request is told before: people by name, teams by name and size, and the roles in
    words. Who it will be is worked out when the request is sent."""
    locale = i18n.current_locale()
    place = i18n.label(department.name_en, department.name_ar, locale)
    called = {role: (i18n.t(f"approvals.role.{role}", locale, department=place), None) for role in ROLES}
    active = people.active().filter(id__in=_ids(steps, "person"))
    called |= {str(id): (name, None) for id, name in active.values_list("id", "display_name")}
    persons = called.keys() - set(ROLES)
    teams = Team.objects.labelled(locale).annotate(size=MEMBER_COUNT).filter(id__in=_ids(steps, "team"))
    called |= {str(team.id): (team.label, team.size) for team in teams}
    return [
        {
            "number": number,
            "name": i18n.name(step["name"]["en"], step["name"]["ar"], locale),
            "rule": step["rule"],
            "approvers": [
                {"label": called[key][0], "count": called[key][1], **({"id": key} if key in persons else {})}
                for one in step["approvers"]
                if (key := one.get("role") or one["id"]) in called
            ],
        }
        for number, step in enumerate(steps, 1)
    ]


def _ids(steps, kind):
    return [approver["id"] for step in steps for approver in _lines(step) if approver["kind"] == kind]


def _names(kind, ids, column="current_version__definition"):
    """That the steps of a request type, as they are published, name one of these people or teams."""
    lines = [
        {"chain": {"steps": [{key: [{"kind": kind, "id": str(id)}]}]}}
        for id in ids
        for key in ("approvers", "alternative")
    ]
    return reduce(or_, (Q(**{f"{column}__contains": line}) for line in lines), Q(pk__in=[]))


def _approves(kind, ids):
    types = RequestType.objects.filter(_names(kind, ids)).values_list("id", "department_id")
    return {reach.Part("approves", id, (DEPARTMENT, department_id)) for id, department_id in types}


# Apart, because who is named stays an approver after leaving the team that is named too.
reach.register_provider("approver_of", lambda user_id: _approves("person", [user_id]))
reach.register_provider(
    "approver_of_by_team",
    lambda user_id: _approves("team", TeamMember.objects.filter(user=user_id).values_list("team", flat=True)),
)


@usage.register_source
def _uses(team):
    """One line for each department, as for the lists of its request types. A draft counts too: it could not be
    published without the team."""
    types = RequestType.objects.filter(_names("team", [team.id]) | _names("team", [team.id], "draft"))
    for department_id in types.values_list("department_id", flat=True).distinct():
        yield {
            "kind": "request_type",
            "place": {DEPARTMENT: department_id},
            "role": i18n.t("approvals.team_decides"),
        }


def approver_rows(type_id, locale):
    """Rows of "People and roles" of a type: who approves in each step of its published version, people
    by name, teams with their size, and the roles in words. Approvers are worked out from the steps, not given."""
    found = RequestType.objects.select_related("current_version").filter(id=type_id).first()
    if not found or not found.current_version:
        return []
    steps = found.current_version.definition.get("chain", {}).get("steps", [])
    department = Department.objects.get(id=found.department_id)
    place = i18n.label(department.name_en, department.name_ar, locale)
    active = people.active().filter(id__in=_ids(steps, "person"))
    called = {str(id): ("person", id, name, None) for id, name in active.values_list("id", "display_name")}
    teams = Team.objects.labelled(locale).annotate(size=MEMBER_COUNT).filter(id__in=_ids(steps, "team"))
    called |= {str(team.id): ("team", team.id, team.label, team.size) for team in teams}
    called |= {
        role: ("relation", None, i18n.t(f"approvals.role.{role}", locale, department=place), None) for role in ROLES
    }
    approver = {"id": None, "key": "approver", "name": i18n.name(*_approver_names(), locale)}
    return [
        {
            "id": None,
            "role": approver,
            "audience": [
                dict(zip(("kind", "id", "label", "detail"), called[key]))
                | ({"as": "alternative"} if group == "alternative" else {})
                for group in ("approvers", "alternative")
                for one in step.get(group, [])
                if (key := one.get("role") or one["id"]) in called
            ],
            "source": {
                "kind": "step",
                "place": None,
                "step": {"number": number, "name": i18n.name(step["name"]["en"], step["name"]["ar"], locale)},
            },
            "can_change": False,
            "opens_requests": True,
            "by": None,
            "since": None,
        }
        for number, step in enumerate(steps, 1)
    ]


def _approver_names():
    return i18n.t("access.approver", "en"), i18n.t("access.approver", "ar")


hooks.register("approver_rows", approver_rows)
