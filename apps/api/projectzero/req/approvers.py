# SPDX-License-Identifier: AGPL-3.0-only

"""Who decides at an approval step.

Nobody decides on their own request: neither the person who asked nor whoever sent it for them, whatever else they are.
And no step is passed because nobody was there to decide.
"""

from typing import NamedTuple
from uuid import UUID

from projectzero.core.permissions import ORG_ACCESS_MANAGE, ORGANIZATION
from projectzero.org import access, people, teams
from projectzero.org.access import managers
from projectzero.org.models import Person


class Found(NamedTuple):
    # ID of the person -> the lines of the step that lead to them. A line with `instead_of` names whom they replace.
    people: dict
    # Nobody whom the step names can decide, so the managers of the department were asked, or else the org admins.
    flagged: bool = False
    # And none of those can either.
    blocked: bool = False


def resolve(step, request):
    """`step` is one of the steps of a version, as a manager wrote it."""
    return settle(_expand(step, request), request)


def settle(named, request):
    """`named` are pairs of a person's ID and the line that leads to them. Those who cannot decide are left out, and if
    nobody remains, others are found."""
    if found := _eligible(named, request):
        return Found(found)
    for role, others in (
        ("department_manager", managers.department_managers(request.department_id)),
        ("org_admin", access.holders(ORG_ACCESS_MANAGE, {ORGANIZATION: True})),
    ):
        if found := _eligible([(id, {"kind": "fallback", "role": role}) for id in others], request):
            return Found(found, flagged=True)
    return Found({}, blocked=True)


def _expand(step, request):
    themselves = of_the_request(request)
    for line in step["approvers"]:
        named = _people_of(line, request)
        others = named - themselves
        yield from ((id, line) for id in others)
        # In a team the others decide. Alone in it, or named in any other way, their own manager does it for them.
        if line["kind"] != "team" or not others:
            for id in named & themselves:
                yield _manager_of(id), {**line, "instead_of": str(id)}


def _people_of(line, request):
    match line:
        case {"kind": "person"}:
            return {UUID(line["id"])}
        case {"kind": "team"}:
            return teams.member_ids(line["id"])
        case {"role": "requester_manager"}:
            return {_manager_of(request.asker_id)} - {None}
        case {"role": "department_manager"}:
            return managers.department_managers(request.department_id)
    raise ValueError(f"An approval step cannot name {line!r}")


def _eligible(named, request):
    named, found = list(named), {}
    may = people.active().exclude(id__in=of_the_request(request)).filter(id__in={id for id, _ in named} - {None})
    may = set(may.values_list("id", flat=True))
    for id, line in named:
        if id in may and line not in found.setdefault(id, []):
            found[id].append(line)
    return found


def of_the_request(request):
    """Whose request it is, so that they never decide about it. Who is responsible for a service account counts as the
    one who asked."""
    return {request.requester_id, request.submitted_by_id, request.asker_id} - {None}


def _manager_of(user_id):
    return Person.objects.filter(user=user_id).values_list("manager_id", flat=True).first()
