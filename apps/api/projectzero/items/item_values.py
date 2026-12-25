# SPDX-License-Identifier: AGPL-3.0-only

"""The custom field values of project work items, as one person may read and change them.

A request has its own addresses. Here it is as absent as an item that does not exist.
"""

from contextlib import suppress

from django.db import transaction

from projectzero.core import audit, hooks, i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items import field_access, field_files, fields, values
from projectzero.org import access
from projectzero.org.models import Department
from plane.db.models import FileAsset, Issue

audit.register_action("item.values_changed", "work_item", keys=("fields",))


def read_for(user_id, issue_ids, *, error_locale=None):
    """`{issue_id: {field_id: value}}` for those of the items that the person may read, with the fields they may see."""
    items = _readable(user_id, issue_ids).values_list("id", "project_id")
    visible = {}
    for project_id in {project_id for _, project_id in items}:
        visible |= field_access.visible_fields(user_id, {PROJECT: project_id})
    found = values.read([id for id, _ in items], visible, error_locale=error_locale)
    return shown(user_id, found, visible)


def shown(user_id, found, visible):
    """What `values.read` found, as the person sees it: a related item that they may not open is private, and a file
    that was deleted from the item is missing. `visible` holds the fields that `found` was read for."""

    def ids_of(field_type):
        """Also of the type with several of them."""
        return {
            one
            for each in found.values()
            for field_id, value in each.items()
            if fields.ONE_OF.get(visible[field_id].type, visible[field_id].type) == field_type
            for one in (value if isinstance(value, list) else [value])
        }

    related, files = _related(user_id, ids_of("relation")), files_of(ids_of("file"))
    named = Department.objects.labelled(i18n.current_locale()).filter(id__in=ids_of("department"))
    departments = {str(each.id): {"id": str(each.id), "name": each.label} for each in named}

    def one(field_id, value):
        match visible[field_id].type:
            case "relation":
                return related.get(value, {"private": True})
            case "department":
                return departments.get(value)
            case "file":
                return files.get(value)
            case "files":
                return [files[one] for one in value if one in files] or None
        return value

    return {
        issue_id: {id: value for id, stored in each.items() if (value := one(id, stored)) is not None}
        for issue_id, each in found.items()
    }


@transaction.atomic
def write(user, issue_id, raw, *, ai_assisted=False):
    """Save `{field_id: raw}`, all of it or nothing, and return what `read_for` then gives for the item.

    A field, related item or file the person may not see is refused like one that does not exist. `required` is asked
    only of the fields in `raw`, because a field can become required later.
    """
    # Serialize with other value changes before checking which fields still hold a selected file.
    items = _readable(user.id, [issue_id]).select_for_update(of=("self",), no_key=True)
    item = items.select_related("project").first()
    if not item:
        raise NotFound()
    place = {PROJECT: item.project_id}
    if not access.can(user.id, PROJECT_ITEMS_WRITE, place):
        raise Refused()

    visible = field_access.visible_fields(user.id, place)
    editable = field_access.editable_ids(user.id, place, visible=visible)
    wrong = {id: "not_editable" if id in visible else "unknown_field" for id in raw if id not in editable}
    for kind in ("relation", "file", "files", "department"):
        given = {id: raw[id] for id in raw if id in editable and visible[id].type == kind}
        wrong |= _closed_references(user.id, item.id, kind, given)
    try:
        values.set(issue_id, raw, [_question(visible[id]) for id in raw if id not in wrong], check_required=True)
    except Invalid as refused:
        wrong |= refused.details["fields"]
    if wrong:
        raise Invalid("invalid_answers", {"fields": wrong}, message_key="fields.errors.invalid_answers")

    if ai_assisted and raw:
        # Like Plane's own edits of an item, a change that a person made alone is not recorded.
        audit.record(
            "item.values_changed",
            actor=user,
            target_id=item.id,
            target_ref=_number(item),
            project_id=item.project_id,
            after={"fields": list(raw)},
            ai_assisted=True,
        )
    return read_for(user.id, [issue_id])[issue_id]


def _readable(user_id, issue_ids):
    """Those in a project that the person may read. Emergency access is not enough: `org/views/item_view.py` alone shows
    such an item, and records that it did."""
    projects, _ = access.readable(user_id)
    return Issue.objects.filter(id__in=issue_ids, project__in=projects)


def _question(field):
    """The field as `values.set` asks for it, with the options that can be chosen now."""
    return {
        "field_id": str(field.id),
        "type": field.type,
        "required": field.required,
        "options": [{"id": option.id} for option in field.options.all() if not option.archived],
        "config": field.config,
    }


def _closed_references(user_id, issue_id, kind, given):
    """Reject references outside the writer's view. Malformed IDs are left to `values.set`."""
    wanted = {}
    for field_id, raw in given.items():
        with suppress(fields.Bad):
            if value := fields.clean(kind, raw):
                wanted[field_id] = {*value} if kind in fields.MULTI else {value}
    if not wanted:
        return {}
    if kind == "department":
        known = {
            *hooks.call("known_departments", user_id, default=Department.objects.none()).values_list("id", flat=True)
        }
        return {field_id: "unknown_department" for field_id, ids in wanted.items() if not ids <= known}
    if kind != "relation":
        hidden = field_files.hidden_files(user_id, issues=[issue_id])
        return {field_id: "unknown_file" for field_id, ids in wanted.items() if hidden & {*map(str, ids)}}
    open_ids = access.visible_issue_ids(user_id, set().union(*wanted.values()))
    return {field_id: "unknown_item" for field_id, ids in wanted.items() if not ids <= {*open_ids}}


def _related(user_id, ids):
    """What is shown of related items. One that the person may not open is missing."""
    open_ids = access.visible_issue_ids(user_id, ids) if ids else ()
    return {
        str(item.id): {
            "id": str(item.id),
            "ref": _number(item),
            "name": item.name,
            "project_id": str(item.project_id),
        }
        for item in Issue.objects.filter(id__in=open_ids).select_related("project")
    }


def _number(item):
    return f"{item.project.identifier}-{item.sequence_id}"


def files_of(ids):
    """A file that was deleted from the item is missing."""
    rows = FileAsset.objects.filter(id__in=ids, is_deleted=False).values_list("id", "attributes")
    return {
        str(id): {"id": str(id), "name": attributes.get("name", ""), "size": attributes.get("size", 0)}
        for id, attributes in rows
    }
