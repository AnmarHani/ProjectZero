# SPDX-License-Identifier: AGPL-3.0-only

"""Where a role applies: `{"organization": True}`, `{"department": <id>}` or `{"project": <id>}`."""

import json
from uuid import UUID

from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT
from orgdesk.org.models import Department
from plane.db.models import Issue, Project


def parse(value):
    """The place in a body, or written as JSON in an address. It may not exist: see `exists`."""
    try:
        [(place_type, id)] = (json.loads(value) if isinstance(value, str) else value).items()
        if place_type == ORGANIZATION and id is True:
            return {ORGANIZATION: True}
        if place_type in (DEPARTMENT, PROJECT):
            return {place_type: UUID(str(id))}
    except (AttributeError, TypeError, ValueError):
        pass
    raise Invalid(details={"fields": {"place": ["invalid"]}})


def exists(place):
    [(place_type, id)] = place.items()
    if place_type == ORGANIZATION:
        return True
    return (projects() if place_type == PROJECT else Department.objects).filter(id=id).exists()


def projects():
    """Those where a role can be held. A department's queue holds requests, and no project role opens those."""
    queues = Department.objects.exclude(queue_project=None).values("queue_project")
    return Project.objects.exclude(id__in=queues)


def of_issue(issue_id):
    """None for an item that does not exist."""
    project_id = Issue.objects.filter(id=issue_id).values_list("project_id", flat=True).first()
    return project_id and {PROJECT: project_id}
