# SPDX-License-Identifier: AGPL-3.0-only

"""Where a role applies: `{"organization": True}`, `{"department": <id>}`, `{"folder": <id>}`, `{"project": <id>}` or
`{"type": <id>}`.

The organization holds departments and shared folders, projects and lists. Departments also hold request types.
Only a folder inside a department can contain request types. A department's queue is no place: nobody holds a
role on it and nothing flows into it.
"""

from collections import defaultdict
from typing import NamedTuple

from django.db.models import OuterRef, Subquery

from projectzero.core import hooks, i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import DEPARTMENT, FOLDER, ORGANIZATION, PROJECT, TYPE
from projectzero.core.place import given
from projectzero.org import changes
from projectzero.org.models import Department, Folder, ProjectPlace, Team
from plane.db.models import Issue, Project, User

ROOT = (ORGANIZATION, True)


class Tree(NamedTuple):
    # (kind, ID) -> the place it is in. The organization is in none.
    parent: dict
    # (kind, ID) -> the places directly in it.
    inside: dict

    def chain(self, place):
        """The place and every place above it, up to the organization. Empty for what is no place."""
        found = []
        while place in self.parent:
            found.append(place)
            place = self.parent[place]
        return found

    def under(self, place):
        """The place and everything in it, however deep."""
        found, todo = [], [place] if place in self.parent else []
        while todo:
            found.append(todo.pop())
            todo += self.inside.get(found[-1], ())
        return found


def tree():
    """Every place, in four queries, once for each request of a browser and each time inside a change."""
    return _tree(None)


@changes.once_per_request
def _tree(_):
    parent = {ROOT: None}
    departments = Department.objects.values_list("id", flat=True)
    parent |= {(DEPARTMENT, id): ROOT for id in departments}
    parent |= {
        (FOLDER, id): (DEPARTMENT, home) if home else ROOT
        for id, home in Folder.objects.values_list("id", "department_id")
    }
    placed = ProjectPlace.objects.filter(project=OuterRef("pk"))
    shown = projects().annotate(
        home=Subquery(placed.values("department")[:1]), folder=Subquery(placed.values("folder")[:1])
    )
    for id, home, folder in shown.values_list("id", "home", "folder"):
        parent[PROJECT, id] = (FOLDER, folder) if folder else (DEPARTMENT, home) if home else ROOT
    for id, home, folder in hooks.call("types_in_places", default=()):
        parent[TYPE, id] = (FOLDER, folder) if folder else (DEPARTMENT, home)
    inside = defaultdict(list)
    for place, above in parent.items():
        if above:
            inside[above].append(place)
    return Tree(parent, dict(inside))


def chain(place):
    """`chain({"type": id})`: the place and every place above it, each in the form of `given`."""
    return [dict([spot]) for spot in tree().chain(key(given(place)))]


def parse(value):
    """The place in a body, or written as JSON in an address. It may not exist: see `exists`.

    The queue of a department is no place for a role, so it is refused as if it did not exist.
    """
    place = given(value)
    if PROJECT in place and is_queue_project(place[PROJECT]):
        raise NotFound()
    return place


def key(place):
    """(place type, ID), the form in which a place can be looked up."""
    [pair] = place.items()
    return pair


def exists(place):
    return key(place) in tree().parent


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
    """{(kind, ID): what it is called} for places, teams and people. Ask `reach.known` first what may be shown."""
    wanted = {kind: [id for each, id in things if each == kind] for kind, _ in things}
    found = {}
    if ORGANIZATION in wanted:
        found[ROOT] = i18n.t("access.organization", locale)
    for kind, model in {DEPARTMENT: Department, FOLDER: Folder, "team": Team}.items():
        for row in model.objects.filter(id__in=wanted.get(kind, [])):
            found[kind, row.id] = i18n.label(row.name_en, row.name_ar, locale)
    for kind, model, name in ((PROJECT, Project, "name"), ("person", User, "display_name")):
        rows = model.objects.filter(id__in=wanted.get(kind, [])).values_list("id", name)
        found |= {(kind, id): label for id, label in rows}
    if TYPE in wanted:
        found |= {(TYPE, id): label for id, label in hooks.call("type_names", wanted[TYPE], locale, default={}).items()}
    return found
