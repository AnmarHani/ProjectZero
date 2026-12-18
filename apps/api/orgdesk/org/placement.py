# SPDX-License-Identifier: AGPL-3.0-only

"""Folders, and the place and the order of everything in the tree.

A role given on a place holds in everything under it, so where a thing is decides who reaches it. Until moving shows
who gains and who loses before it happens (design 6.7), a move that would give anybody more is refused.

Functions with a `ch` take that of an open `changes.change` block. What its actor may do is asked of their own tree.
"""

from django.db.models import Q

from orgdesk.core import audit, i18n, notify
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.permissions import DEPARTMENT, FOLDER, ORGANIZATION, PROJECT, PROJECT_ACCESS_GRANT
from orgdesk.org import access, grants, tree
from orgdesk.org.access import managers, places
from orgdesk.org.models import Department, Folder, ProjectPlace
from plane.db.models import Cycle, Module, Project, User

WHERE = ("department", "folder")
for _done in ("created", "renamed", "deleted"):
    audit.register_action(f"folder.{_done}", "folder")
audit.register_action("project.moved", "project", keys=WHERE)
audit.register_action("request_type.moved", "request_type", keys=WHERE)
audit.register_action("department.reordered", "department", keys=("moved",))
audit.register_action("project.kind_changed", "project", keys=("kind",))
MOVED_BACK = "places.moved_back"
notify.register_kind(MOVED_BACK, about_item=False)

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
    """The folder, or None, if the person may add something there. `word` is one of those in `can`, asked of the
    folder when one is given, otherwise of the department or the organization."""
    kind = "folder" if department_id and folder_id else DEPARTMENT if department_id else ORGANIZATION
    if word not in tree.allowed(access.held(user_id), kind, department_id, folder_id):
        if department_id:
            # What the person does not find in the department does not exist for them (FR-04.13).
            department = tree.find_department(tree.of(user_id), department_id)
            folders = {str(node["id"]) for node in department["children"] if node["kind"] == "folder"}
            if folder_id and str(folder_id) not in folders:
                raise NotFound()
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
    """Its grants are revoked first, each with its log entry, which the foreign key would not write (design 6.7)."""
    folder, node = check_folder(ch.actor.id, "delete", folder_id)
    if any(
        model.objects.filter(in_use, folder=folder).exists() for model, in_use in _kinds.values() if model != Folder
    ):
        message_key = "places.folder_not_empty" if node["children"] else "places.folder_looks_empty"
        raise Conflict("folder_not_empty", message_key=message_key)
    grants.revoke_all(ch, {FOLDER: folder.id})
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
    place = {"project" if kind == "list" else kind: id}
    reached = touch(ch, place)
    held = {user_id: _held_at(user_id, place) for user_id in reached}
    was_ordered = put(row, department_id, folder and Folder.objects.get(id=folder_id), before)
    if was != will:
        reached |= touch(ch, place)
        _refuse_gains(place, held, reached)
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


def touch(ch, place):
    """Whoever a role on the chain of the place reaches may have more or less there after a change of the tree: the
    projector writes their memberships before the change is saved. Returns their IDs."""
    reached = access.reached_by(place)
    ch.affected_users |= reached
    return reached


def _held_at(user_id, place):
    there = access.held(user_id).get(places.key(place))
    return (there.permissions, there.tier) if there else (frozenset(), 0)


def _refuse_gains(place, before, reached):
    """Nobody may come to more by a move until the preview of TK-412 shows them first."""
    for user_id in reached:
        permissions, tier = _held_at(user_id, place)
        old_permissions, old_tier = before.get(user_id, (frozenset(), 0))
        if permissions - old_permissions or tier > old_tier:
            raise Conflict("move_gives_access", message_key="places.move_gives_access")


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


def tell_moved_back(project_id, department_id, count):
    """A project that the change to the one rule took out of its department (design 6.8): its managers and those of
    the department hear why, each in their language."""
    project = Project.objects.get(id=project_id)
    department = Department.objects.get(id=department_id)
    told = managers.department_managers(department_id) | access.holders(PROJECT_ACCESS_GRANT, {PROJECT: project_id})
    for person in User.objects.filter(id__in=told).select_related("profile"):
        locale = i18n.locale_of(person)
        names = {"project": project.name, "department": i18n.label(department.name_en, department.name_ar, locale)}
        notify.send(
            MOVED_BACK,
            [person.id],
            place={PROJECT: project_id},
            title_key="places.moved_back_title",
            text_key="places.moved_back_text",
            params=names | {"count": count},
        )
