# SPDX-License-Identifier: AGPL-3.0-only

"""The tree of places as one person finds it: departments, folders, projects, lists and request types.

Nothing here gives access. What a person has no role on is left out, and nothing tells that it was. So whoever names a
place in a call is asked about the place in their own tree: what is not in it does not exist for them.
"""

from collections import defaultdict
from typing import NamedTuple
from uuid import UUID

from django.db.models import F, OuterRef, Q, Subquery

from projectzero.core import by_token, hooks, i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_SETTINGS_MANAGE,
    DEPT_STRUCTURE_MANAGE,
    DEPT_TYPES_MANAGE,
    FOLDER,
    ORG_DEPARTMENTS_MANAGE,
    ORG_PROJECT_CREATE,
    ORGANIZATION,
    PROJECT,
    PROJECT_MANAGE,
    PROJECT_READ,
    TYPE,
)
from projectzero.org import access
from projectzero.org.access import places
from projectzero.org.models import Department, DepartmentMember, Folder, ProjectPlace
from plane.db.models import ProjectUserProperty


class Row(NamedTuple):
    """Something that the person may open."""

    kind: str
    id: UUID
    label: str
    department_id: UUID | None
    folder_id: UUID | None
    # Among what is beside it, the smallest first.
    order: tuple
    # What only nodes of this kind have.
    more: dict


def allowed(held, kind, department_id=None, id=None, folder_id=None):
    """What a person with the roles of `access.held` may do with a place, in the words of `can`. The one place that
    says so, for the tree and for every change of it. `id` is that of the folder, project, list or type itself.

    What is added to a department or a folder asks for the key there; what flows from above is counted.
    """

    def at(*place):
        return held[place].permissions if place in held else ()

    there = at(DEPARTMENT, department_id)
    builds = DEPT_STRUCTURE_MANAGE in there
    creates = ORG_PROJECT_CREATE in at(ORGANIZATION, True)

    def adds(inside):
        may_build = DEPT_STRUCTURE_MANAGE in inside
        return {"add_project": may_build, "add_list": may_build, "add_type": DEPT_TYPES_MANAGE in inside}

    source = at(FOLDER, folder_id) if folder_id else there
    match kind:
        case "organization":
            words = {
                "add_department": ORG_DEPARTMENTS_MANAGE in at(ORGANIZATION, True),
                "add_folder": creates,
                "add_project": creates,
                "add_list": creates,
            }
        case "department":
            words = {"add_folder": builds, **adds(there), "settings": DEPT_SETTINGS_MANAGE in there, "reorder": builds}
        case "folder" if department_id is None:
            manages = DEPT_STRUCTURE_MANAGE in at(FOLDER, id)
            words = {"add_project": manages, "add_list": manages, "rename": manages, "delete": manages}
        case "folder":
            words = {**adds(at(FOLDER, id)), "rename": builds, "delete": builds}
        case "project" | "list":
            manages = PROJECT_MANAGE in at(PROJECT, id)
            # Out of its department, or into one where the person builds.
            somewhere = (
                department_id or creates or any(DEPT_STRUCTURE_MANAGE in there.permissions for there in held.values())
            )
            leaves = DEPT_STRUCTURE_MANAGE in source if department_id or folder_id else manages
            words = {"settings": manages, "move": leaves and somewhere}
        case "type":
            words = {"settings": DEPT_TYPES_MANAGE in at(TYPE, id), "move": DEPT_TYPES_MANAGE in source}
    return [word for word, may in words.items() if may]


def of(user_id):
    """The answer of `GET /api/pz/tree/`. The same few queries for any number of places."""
    held, locale = access.held(user_id), i18n.current_locale()
    is_limited = by_token.places_of(user_id) is not None
    types, open_requests = (), {}
    if by_token.allows("requests") and not is_limited:
        types, open_requests = hooks.call("types_in_tree", user_id, default=((), {}))
    inside = defaultdict(list)
    for row in (*_projects(user_id, held), *types):
        inside[row.department_id, row.folder_id].append(row)

    holds_types = {folder for _, _, folder in hooks.call("types_in_places", default=()) if folder}

    def actions(row):
        words = allowed(held, row.kind, row.department_id, row.id, row.folder_id)
        if row.kind == FOLDER and "rename" in words and row.id not in holds_types:
            words.append("move")
        return words

    def nodes(department_id, folder_id=None):
        return [
            {
                "kind": row.kind,
                "id": row.id,
                "label": row.label,
                "can": actions(row),
                **row.more,
            }
            for row in sorted(inside[department_id, folder_id], key=lambda row: row.order)
        ]

    ids = {department_id for department_id, _ in inside} | open_requests.keys()
    # A role reaches every place under the one where it was given: only one that does something there shows it.
    acts = {place for place, there in held.items() if there.permissions}
    ids |= {id for place_type, id in acts if place_type == DEPARTMENT}
    # Reader acts on projects, so an explicit grant on an empty shared folder has no acting keys yet.
    # An inherited organization role alone must never reveal the folder's name.
    shared_directly = {
        place[1]
        for place, there in held.items()
        if place[0] == FOLDER and any(start == place for _, start in there.sources)
    }
    # Whoever has a role on a folder finds it in its department, also while it is empty.
    ids |= set(
        Folder.objects.filter(id__in=[id for kind, id in acts if kind == FOLDER]).values_list("department", flat=True)
    )
    if not is_limited:
        ids |= set(DepartmentMember.objects.filter(user=user_id).values_list("department_id", flat=True))
    ids.discard(None)
    for folder in Folder.objects.labelled(locale).filter(Q(department__in=ids) | Q(department=None)):
        home = folder.department_id
        may_add = any(word.startswith("add_") for word in allowed(held, "folder", home, folder.id))
        if inside[home, folder.id] or may_add or (home is None and folder.id in shared_directly):
            more = {"children": nodes(home, folder.id)}
            order = (folder.sort_order, folder.created_at)
            inside[home, None].append(Row("folder", folder.id, folder.label, home, None, order, more))
    return {
        "can": allowed(held, ORGANIZATION),
        "departments": [
            {
                "id": department.id,
                "code": department.code,
                "label": department.label,
                "can": allowed(held, DEPARTMENT, department.id),
                "requests": {"open": open_requests[department.id]} if department.id in open_requests else None,
                "children": nodes(department.id),
            }
            for department in Department.objects.labelled(locale).filter(id__in=ids)
        ],
        "projects": nodes(None),
    }


def find(answer, kind, id):
    """(the node, its department, its folder) in an answer of `of`. The last two are None where there is none."""
    for department in (None, *answer["departments"]):
        beside = department["children"] if department else answer["projects"]
        for folder in (None, *(node for node in beside if node["kind"] == "folder")):
            for node in folder["children"] if folder else beside:
                if (node["kind"], node["id"]) == (kind, id):
                    return node, department, folder
    raise NotFound()


def find_department(answer, id):
    for department in answer["departments"]:
        if department["id"] == id:
            return department
    raise NotFound()


def _projects(user_id, held):
    """Those that the person may read through a role. Emergency access to an item opens no project."""
    ids = [
        id for (place_type, id), there in held.items() if place_type == PROJECT and PROJECT_READ in there.permissions
    ]
    placed = ProjectPlace.objects.in_bulk(ids)
    # Of the shared ones everybody has an order of their own, the one that they have in Plane.
    own = ProjectUserProperty.objects.filter(user=user_id, project=OuterRef("pk")).values("sort_order")[:1]
    found = places.projects().filter(id__in=ids, archived_at=None).annotate(own=Subquery(own))
    for number, project in enumerate(found.order_by(F("own").asc(nulls_last=True), "name")):
        place = placed.get(project.id) or ProjectPlace(project=project)
        order = (place.sort_order, place.created_at) if place.department_id or place.folder_id else (number,)
        more = {"code": project.identifier, "logo_props": project.logo_props}
        yield Row(place.kind, project.id, project.name, place.department_id, place.folder_id, order, more)
