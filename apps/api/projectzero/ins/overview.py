# SPDX-License-Identifier: AGPL-3.0-only

"""Numbers about the whole organization, for org admins who may not open what is counted.

Nothing here reads a title, a text, a file or who is involved in an item. The name of a project and who manages it are
no content: "Roles and access" shows them to the same people.
"""

from django.db.models import Count

from projectzero.org.access import managers, places
from projectzero.req import overview as requests
from plane.db.models import Issue, ProjectMember, StateGroup, User

_sources = {}


def register_source(name, fn):
    """`fn()` gives the rows under this name. It is not told who reads them, so it may count and nothing else."""
    if name in _sources:
        raise ValueError(f"The overview already has {name!r}")
    _sources[name] = fn


register_source("requests", requests.by_type)


def counts():
    return {"requests": []} | {name: fn() for name, fn in _sources.items()} | {"projects": _projects()}


def _projects():
    # As `Issue.issue_objects`, on which Plane's own lists are built, but an archived project keeps its number.
    items = Issue.objects.filter(archived_at=None, is_draft=False).exclude(state__group=StateGroup.TRIAGE)
    tasks = _by_project(items)
    members = _by_project(ProjectMember.objects.filter(is_active=True, member__is_active=True, member__is_bot=False))
    projects = list(places.projects().order_by("name").values_list("id", "name"))
    manages = {id: managers.project_managers(id) for id, _ in projects}
    people = User.objects.filter(id__in=set().union(*manages.values())).order_by("display_name", "id")
    names = list(people.values("id", "display_name"))
    return [
        {
            "id": id,
            "name": name,
            "managers": [person for person in names if person["id"] in manages[id]],
            "task_count": tasks.get(id, 0),
            "member_count": members.get(id, 0),
        }
        for id, name in projects
    ]


def _by_project(rows):
    return dict(rows.order_by().values_list("project").annotate(Count("id")))
