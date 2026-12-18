# SPDX-License-Identifier: AGPL-3.0-only

"""Folders, and the place and the order of everything in the tree. Nobody gains or loses access by any of it.

Functions with a `ch` take that of an open `changes.change` block. What its actor may do is asked of their own tree.
"""

from django.db.models import Q

from orgdesk.core import audit
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.permissions import DEPARTMENT, ORGANIZATION
from orgdesk.org import access, tree
from orgdesk.org.models import Department, Folder, ProjectPlace
from plane.db.models import Cycle, Module

WHERE = ("department", "folder")
for _done in ("created", "renamed", "deleted"):
    audit.register_action(f"folder.{_done}", "folder")
audit.register_action("project.moved", "project", keys=WHERE)
audit.register_action("request_type.moved", "request_type", keys=WHERE)
audit.register_action("department.reordered", "department", keys=("moved",))
audit.register_action("project.kind_changed", "project", keys=("kind",))

# Kind -> the table that holds its place, and which of its rows are in use. What is archived, retired or deleted is in
# nobody's tree, so it keeps no folder from being deleted.
_kinds = {
    "folder": (Folder, Q()),
    "project": (ProjectPlace, Q(project__deleted_at=None, project__archived_at=None)),
}
# Requests are numbered in the department of their type. A folder may hold types.
STAYS = ("folder", "type")


def register(kind, model, in_use):
    """`orgdesk.req` adds the request types. The model has the columns `department`, `folder` and `sort_order`."""
    _kinds[kind] = model, in_use


def check_add(user_id, word, department_id=None, folder_id=None):
    """The folder, or None, if the person may add something there. `word` is one of those in `can`."""
    if word not in tree.allowed(access.held(user_id), DEPARTMENT if department_id else ORGANIZATION, department_id):
        if department_id:
            tree.find_department(tree.of(user_id), department_id)
        raise Refused()
    if department_id and not Department.objects.filter(id=department_id).exists():
        raise NotFound()
    folder = folder_id and Folder.objects.filter(id=folder_id, department=department_id).first()
    if folder_id and not folder:
        raise NotFound()
    return folder


def check_folder(user_id, word, folder_id):
    """(the folder, its node) if the person may do this with it."""
    node, *_ = tree.find(tree.of(user_id), "folder", folder_id)
    if word not in node["can"]:
        raise Refused()
    return Folder.objects.get(id=folder_id), node


def create_folder(ch, department_id, *, name_en="", name_ar=""):
    check_add(ch.actor.id, "add_folder", department_id)
    folder = Folder(department_id=department_id, name_en=name_en, name_ar=name_ar)
    _check_names(folder)
    put(folder, department_id)
    _record(ch, "folder.created", folder)
    return folder


def rename_folder(ch, folder_id, *, name_en="", name_ar=""):
    folder, _ = check_folder(ch.actor.id, "rename", folder_id)
    folder.name_en, folder.name_ar = name_en, name_ar
    _check_names(folder)
    folder.save(update_fields=["name_en", "name_ar", "updated_at"])
    _record(ch, "folder.renamed", folder)


def delete_folder(ch, folder_id):
    folder, node = check_folder(ch.actor.id, "delete", folder_id)
    if any(
        model.objects.filter(in_use, folder=folder).exists() for model, in_use in _kinds.values() if model != Folder
    ):
        message_key = "places.folder_not_empty" if node["children"] else "places.folder_looks_empty"
        raise Conflict("folder_not_empty", message_key=message_key)
    _record(ch, "folder.deleted", folder)
    folder.delete()


def move(ch, kind, id, department_id=None, folder_id=None, before=None):
    """Put something into a place, before another thing there or last. Without a department a project is shared."""
    answer = tree.of(ch.actor.id)
    node, old_department, old_folder = tree.find(answer, kind, id)
    department = department_id and tree.find_department(answer, department_id)
    folder, home, _ = tree.find(answer, "folder", folder_id) if folder_id else (None, department, None)
    if home is not department:
        raise NotFound()
    if kind in STAYS and department is not old_department:
        code = f"{kind}_stays_in_department"
        raise Invalid(code, message_key=f"places.{code}")
    was, will = (
        {"department": one and one["id"], "folder": other and other["id"]}
        for one, other in ((old_department, old_folder), (department, folder))
    )
    if department and "reorder" not in department["can"] or was != will and "move" not in node["can"]:
        raise Refused()
    beside = folder["children"] if folder else department["children"] if department else ()
    if before and before not in {each["id"] for each in beside if each is not node}:
        raise Invalid(details={"fields": {"before": ["invalid"]}})
    if not department and was == will:
        return  # Of the shared ones everybody has an order of their own.

    model, _ = _kinds["project" if kind == "list" else kind]
    row = model.objects.filter(pk=id).first() or ProjectPlace(project_id=id)
    was_ordered = put(row, department_id, folder and Folder.objects.get(id=folder_id), before)
    if was != will:
        _record(ch, "request_type.moved" if kind == "type" else "project.moved", row, was, will)
    elif was_ordered:
        about = {"target_id": department_id, "department_id": department_id}
        thing = {"type": "request_type", "list": "project"}.get(kind, kind)
        ch.audit("department.reordered", **about, after={"moved": {thing: id}})


def change_kind(ch, project, kind):
    """Turn a list into a project, or a project into a list while it has no cycle and no module (FR-36.7).

    A list keeps Plane's Cycles and Modules off, and a project gets them back. Its place in the tree stays.
    """
    row = ProjectPlace.objects.filter(project=project).first()
    was = row.kind if row else ProjectPlace.Kind.PROJECT
    if was == kind:
        return
    if kind == ProjectPlace.Kind.LIST:
        # Archived ones too, because they can be brought back.
        counts = {"cycles": Cycle.objects.filter(project=project).count()}
        counts["modules"] = Module.objects.filter(project=project).count()
        if any(counts.values()):
            raise Conflict("has_cycles_or_modules", counts, message_key="places.has_cycles_or_modules")
    if row:
        row.kind = kind
        row.save(update_fields=["kind", "updated_at"])
    else:
        # A shared project has no row yet. It stays shared.
        put(ProjectPlace(project=project, kind=kind), None)
    is_project = kind == ProjectPlace.Kind.PROJECT
    type(project).objects.filter(pk=project.pk).update(cycle_view=is_project, module_view=is_project)
    about = {"target_id": project.id, "target_ref": project.identifier, "project_id": project.id}
    ch.audit("project.kind_changed", **about, before={"kind": was}, after={"kind": kind})


def put(row, department_id, folder=None, before=None):
    """The one function that writes a place, also of a new row. Returns whether the order is another one now."""
    if folder and folder.department_id != department_id:
        raise ValueError("A folder holds only what is in its department")
    old, new = [], []
    if department_id:
        old = _beside(department_id, folder)
        new = [each for each in old if each.pk != row.pk]
        new.insert(next((at for at, each in enumerate(new) if each.pk == before), len(new)), row)
        for number, each in enumerate(new):
            if each is not row and each.sort_order != number:
                type(each).objects.filter(pk=each.pk).update(sort_order=number)
    row.department_id, row.sort_order = department_id, new.index(row) if new else 0
    columns = ["department", "sort_order"]
    if not isinstance(row, Folder):
        row.folder = folder
        columns.append("folder")
    row.save(update_fields=None if row._state.adding else columns)
    return [each.pk for each in old] != [each.pk for each in new]


def _beside(department_id, folder):
    """The rows in one place in their order, whoever may see them."""
    rows = []
    for model, _ in _kinds.values():
        if model is not Folder:
            rows += model.objects.filter(department=department_id, folder=folder).only("sort_order", "created_at")
        elif not folder:
            rows += model.objects.filter(department=department_id).only("sort_order", "created_at")
    return sorted(rows, key=lambda row: (row.sort_order, row.created_at))


def _check_names(folder):
    others = Folder.objects.filter(department=folder.department_id).exclude(pk=folder.pk)
    for column in ("name_en", "name_ar"):
        name = getattr(folder, column)
        if name and others.filter(**{f"{column}__iexact": name}).exists():
            raise Conflict("name_taken", {"name": name}, message_key="places.name_taken")


def _record(ch, action, row, before=None, after=None):
    about = {"target_id": row.pk, "department_id": row.department_id}
    if isinstance(row, ProjectPlace):
        about = {"target_id": row.pk, "target_ref": row.project.identifier, "project_id": row.pk}
    ch.audit(action, **about, before=before, after=after)
