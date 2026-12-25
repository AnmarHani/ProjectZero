# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The single writer for places, including moves and their access preview."""

import json

from django.utils.crypto import constant_time_compare, salted_hmac
from django.db.models import Q

from projectzero.core import audit, i18n, notify
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    DEPT_TYPES_MANAGE,
    FOLDER,
    ORG_ACCESS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ACCESS_GRANT,
    TYPE,
)
from projectzero.items import labels as shared_labels, status_sets
from projectzero.org import access, audience, grants, people, roles, tree
from projectzero.org.access import managers, move as impact, places
from projectzero.org.models import Department, Folder, ProjectPlace
from plane.db.models import Cycle, Module, Project, User

WHERE = ("department", "folder", *impact.GROUPS, *(key + "_people" for key in impact.GROUPS))
audit.register_action("folder.moved", "folder", keys=WHERE)
MOVED = "places.moved"
notify.register_kind(MOVED, about_item=False)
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


def register(kind, model, in_use):
    """`projectzero.req` adds the request types. The model has the columns `department`, `folder` and `sort_order`."""
    _kinds[kind] = model, in_use


def check_add(user_id, word, department_id=None, folder_id=None):
    """The folder, or None, if the person may add something there. `word` is one of those in `can`, asked of the
    folder when one is given, otherwise of the department or the organization."""
    kind = "folder" if folder_id else DEPARTMENT if department_id else ORGANIZATION
    if word not in tree.allowed(access.held(user_id), kind, department_id, folder_id):
        if folder_id and not department_id:
            tree.find(tree.of(user_id), "folder", folder_id)
        if department_id:
            # What the person does not find in the department does not exist for them.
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
    if department_id is None:
        owner = audience.make([{"kind": "person", "id": ch.actor.id}])
        grants.give(ch, roles.builtin("manager"), owner, {FOLDER: folder.id})
    _record(ch, "folder.created", folder)
    return folder


def rename_folder(ch, folder_id, *, name_en="", name_ar=""):
    folder, _ = check_folder(ch.actor.id, "rename", folder_id)
    folder.name_en, folder.name_ar = name_en, name_ar
    _check_names(folder)
    folder.save(update_fields=["name_en", "name_ar", "updated_at"])
    _record(ch, "folder.renamed", folder)


def delete_folder(ch, folder_id):
    """Its grants are revoked first, each with its log entry, which the foreign key would not write."""
    folder, node = check_folder(ch.actor.id, "delete", folder_id)
    if any(
        model.objects.filter(in_use, folder=folder).exists() for model, in_use in _kinds.values() if model != Folder
    ):
        message_key = "places.folder_not_empty" if node["children"] else "places.folder_looks_empty"
        raise Conflict("folder_not_empty", message_key=message_key)
    grants.revoke_all(ch, {FOLDER: folder.id})
    _record(ch, "folder.deleted", folder)
    folder.delete()


def _spot(department, folder):
    if folder:
        return FOLDER, folder["id"]
    return (DEPARTMENT, department["id"]) if department else places.ROOT


def _locations(answer):
    result = {places.ROOT: i18n.t("access.organization")}

    def add(nodes):
        for node in nodes:
            kind = PROJECT if node["kind"] == "list" else node["kind"]
            result[kind, node["id"]] = node["label"]
            add(node.get("children", []))

    for department in answer["departments"]:
        result[DEPARTMENT, department["id"]] = department["label"]
        add(department["children"])
    add(answer["projects"])
    return result


def _check(user_id, kind, id, department, folder, before):
    answer = tree.of(user_id)
    node, old_department, old_folder = tree.find(answer, kind, id)
    target = department and tree.find_department(answer, department)
    into, home, _ = tree.find(answer, FOLDER, folder) if folder else (None, target, None)
    if home is not target:
        raise NotFound()
    source = _spot(old_department, old_folder)
    destination = _spot(target, into)
    beside = (into or target or {}).get("children", ())
    if before and before not in {each["id"] for each in beside if each is not node}:
        raise Invalid(details={"fields": {"before": ["invalid"]}})
    if source == destination:
        if old_department and "reorder" not in old_department["can"]:
            raise Refused()
        if not old_department and "move" not in node["can"]:
            raise Refused()
    else:
        if kind == TYPE and old_department is not target:
            raise Invalid("type_stays_in_department", message_key="places.type_stays_in_department")
        if kind == FOLDER and _holds_types(id):
            if "rename" not in node["can"]:
                raise Refused()
            raise Invalid("folder_holds_types", message_key="places.folder_holds_types")
        action = {TYPE: "add_type", FOLDER: "add_folder"}.get(kind, "add_project")
        if "move" not in node["can"] or action not in (into or target or answer)["can"]:
            raise Refused()
        if old_department and not department and "add_project" not in answer["can"]:
            raise Refused()
    return answer, source, destination


def _holds_types(folder):
    return TYPE in _kinds and _kinds[TYPE][0].objects.filter(folder_id=folder).exists()


def _preview(user_id, thing, answer, source, destination):
    labels = _locations(answer)
    decides = {ORG_ACCESS_MANAGE, DEPT_ACCESS_GRANT, DEPT_TYPES_MANAGE, PROJECT_ACCESS_GRANT}
    knows_groups = any(there.permissions & decides for there in access.held(user_id).values())
    result, reached, signature, log = impact.compare(thing, destination, labels, user_id, knows_groups)
    told = set()
    for spot in {source, destination} - {places.ROOT}:
        told |= access.holders(DEPT_ACCESS_GRANT, dict([spot]))
    names = people.active().filter(id__in=told).order_by("id").values_list("id", "display_name")
    current_home = _where(source, answer)["department"]
    new_home = _where(destination, answer)["department"]
    statuses = status_sets.moving(user_id, thing, new_home) if current_home != new_home else None
    result.update(
        statuses=statuses,
        labels=shared_labels.moving(user_id, thing, new_home) if current_home != new_home else None,
        told=[{"kind": "person", "id": id, "label": name} for id, name in names],
    )
    # Bind the caller, branch, endpoints and actual people, even if a team changed but its size did not.
    payload = json.dumps([user_id, thing, source, destination, result, signature], default=str, sort_keys=True)
    result["token"] = salted_hmac("projectzero.move", payload, algorithm="sha256").hexdigest()
    return result, reached, told, log


def preview(user_id, kind, id, department=None, folder=None, before=None):
    checked = _check(user_id, kind, id, department, folder, before)
    result, _, _, _ = _preview(user_id, (PROJECT if kind == "list" else kind, id), *checked)
    return result


def _where(spot, answer):
    if spot[0] == FOLDER:
        _, department, _ = tree.find(answer, FOLDER, spot[1])
        return {"department": department and department["id"], "folder": spot[1]}
    return {"department": spot[1] if spot[0] == DEPARTMENT else None, "folder": None}


def move(ch, kind, id, department=None, folder=None, before=None, token=None, status_map=None):
    """Recheck permissions and the preview inside the same serialized change as the write."""
    answer, source, destination = _check(ch.actor.id, kind, id, department, folder, before)
    kind = PROJECT if kind == "list" else kind
    model, _ = _kinds[kind]
    row = model.objects.filter(pk=id).first() or ProjectPlace(project_id=id)
    into = folder and Folder.objects.get(id=folder)
    if source == destination and token is None:
        if department and put(row, department, into, before):
            thing = "request_type" if kind == TYPE else kind
            ch.audit(
                "department.reordered", target_id=department, department_id=department, after={"moved": {thing: id}}
            )
        return

    thing = (kind, id)
    result, reached, told, log = _preview(ch.actor.id, thing, answer, source, destination)
    changes_access = result["gain_people"] or result["lose_people"]
    if (changes_access or result["statuses"] or result["labels"] or token is not None) and not constant_time_compare(
        token, result["token"]
    ):
        raise Conflict("preview_changed", result, message_key="places.preview_changed")
    if source == destination:
        return
    if result["statuses"]:
        status_sets.apply_move(ch.actor, result["statuses"], status_map or {})
    if result["labels"]:
        shared_labels.apply_move(ch.actor, thing, department, result["labels"])
    if kind == FOLDER:
        row.department_id = department
        _check_names(row)
    put(row, department, into, before)
    if kind == FOLDER:
        ProjectPlace.objects.filter(folder=row).update(department_id=department)
    ch.affected_users |= reached
    was, will = _where(source, answer), _where(destination, answer)
    if changes_access:
        # The audit log may include IDs and counts, never a name from a place closed to a log reader.
        will.update(log)
        for group in impact.GROUPS:
            will[group + "_people"] = result[group + "_people"]
        notify.send(
            MOVED,
            told,
            title_key="places.moved_title",
            text_key="places.moved_text",
            params={"actor": ch.actor.display_name, "gain": result["gain_people"], "lose": result["lose_people"]},
        )
    action = "request_type" if kind == TYPE else kind
    _record(ch, f"{action}.moved", row, was, will)


def change_kind(ch, project, kind):
    """Turn a list into a project, or a project into a list while it has no cycle and no module.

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


def put(row, department_id, folder=None, before=None):
    """The one function that writes a place, also of a new row. Returns whether the order is another one now."""
    if folder and folder.department_id != department_id:
        raise ValueError("A folder holds only what is in its department")
    old, new = [], []
    if department_id or folder:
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
            raise Conflict(
                "name_taken",
                {"name": name},
                message_key="places.name_taken" if folder.department_id else "places.root_name_taken",
            )


def _record(ch, action, row, before=None, after=None):
    about = {"target_id": row.pk, "department_id": row.department_id}
    if isinstance(row, ProjectPlace):
        about = {"target_id": row.pk, "target_ref": row.project.identifier, "project_id": row.pk}
    ch.audit(action, **about, before=before, after=after)


def tell_moved_back(project_id, department_id, count):
    """A project that the change to the one rule took out of its department: its managers and those of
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
