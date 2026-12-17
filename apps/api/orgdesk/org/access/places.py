# SPDX-License-Identifier: AGPL-3.0-only

"""Where a role applies: `{"organization": True}`, `{"department": <id>}` or `{"project": <id>}`."""

import json
from uuid import UUID

from orgdesk.core import i18n
from orgdesk.core.errors import Invalid, NotFound
from orgdesk.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT
from orgdesk.org.models import Department, Group
from plane.db.models import Issue, Project, User


def parse(value):
    """The place in a body, or written as JSON in an address. It may not exist: see `exists`.

    The queue of a department is no place for a role, so it is refused as if it did not exist.
    """
    place = given(value)
    if PROJECT in place and is_queue_project(place[PROJECT]):
        raise NotFound()
    return place


def given(value):
    """`parse` for a view that says whether the caller may decide there before it says whether the place `exists`.
    There, "not found" for a queue would tell what the ID belongs to."""
    try:
        [(place_type, id)] = (json.loads(value) if isinstance(value, str) else value).items()
        if place_type == ORGANIZATION and id is True:
            return {ORGANIZATION: True}
        if place_type in (DEPARTMENT, PROJECT):
            return {place_type: UUID(str(id))}
    except (AttributeError, TypeError, ValueError):
        pass
    raise Invalid(details={"fields": {"place": ["invalid"]}})


def key(place):
    """(place type, ID), the form in which a place can be looked up."""
    [pair] = place.items()
    return pair


def exists(place):
    place_type, id = key(place)
    if place_type == ORGANIZATION:
        return True
    return (projects() if place_type == PROJECT else Department.objects).filter(id=id).exists()


def projects():
    """Those where a role can be held. A department's queue holds requests, and no project role opens those."""
    queues = Department.objects.exclude(queue_project=None).values("queue_project")
    return Project.objects.exclude(id__in=queues)


def is_queue_project(project_id):
    return Department.objects.filter(queue_project=project_id).exists()


def of_issue(issue_id):
    """None for an item that does not exist."""
    project_id = Issue.objects.filter(id=issue_id).values_list("project_id", flat=True).first()
    return project_id and {PROJECT: project_id}


def names(things, locale):
    """{(kind, ID): what it is called} for places, groups and people. Ask `reach.known` first what may be shown."""
    wanted = {kind: [id for each, id in things if each == kind] for kind, _ in things}
    found = {}
    if ORGANIZATION in wanted:
        found[ORGANIZATION, True] = i18n.t("access.organization", locale)
    for kind, model in {DEPARTMENT: Department, "group": Group}.items():
        for row in model.objects.filter(id__in=wanted.get(kind, [])):
            found[kind, row.id] = i18n.label(row.name_en, row.name_ar, locale)
    for kind, model, name in ((PROJECT, Project, "name"), ("person", User, "display_name")):
        rows = model.objects.filter(id__in=wanted.get(kind, [])).values_list("id", name)
        found |= {(kind, id): label for id, label in rows}
    return found
