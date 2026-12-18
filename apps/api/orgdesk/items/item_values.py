# SPDX-License-Identifier: AGPL-3.0-only

"""The custom field values of project work items, as one person may read and change them.

A request has its own addresses. Here it is as absent as an item that does not exist.
"""

from contextlib import suppress

from django.db import transaction

from orgdesk.core import audit
from orgdesk.core.errors import Invalid, NotFound, Refused
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import field_access, fields, values
from orgdesk.org import access
from plane.db.models import FileAsset, Issue

audit.register_action("item.values_changed", "work_item", keys=("fields",))


def read_for(user_id, issue_ids):
    """`{issue_id: {field_id: value}}` for those of the items that the person may read, with the fields they may see."""
    items = _readable(user_id, issue_ids).values_list("id", "project_id")
    visible = {}
    for project_id in {project_id for _, project_id in items}:
        visible |= field_access.visible_fields(user_id, {PROJECT: project_id})
    return shown(user_id, values.read([id for id, _ in items], visible), visible)


def shown(user_id, found, visible):
    """What `values.read` found, as the person sees it: a related item that they may not open is private, and a file
    that was deleted from the item is missing. `visible` holds the fields that `found` was read for."""

    def ids_of(field_type):
        return {
            value for each in found.values() for field_id, value in each.items() if visible[field_id].type == field_type
        }

    related, files = _related(user_id, ids_of("relation")), _files(ids_of("file"))

    def one(field_id, value):
        match visible[field_id].type:
            case "relation":
                return related.get(value, {"private": True})
            case "file":
                return files.get(value)
        return value

    return {
        issue_id: {id: value for id, stored in each.items() if (value := one(id, stored)) is not None}
        for issue_id, each in found.items()
    }


@transaction.atomic
def write(user, issue_id, raw, *, ai_assisted=False):
    """Save `{field_id: raw}`, all of it or nothing, and return what `read_for` then gives for the item.

    A field that the person may not see is refused like one that does not exist, and so is a related item that they
    may not open. `required` is asked only of the fields in `raw`, because a field can become required later.
    """
    item = _readable(user.id, [issue_id]).select_related("project").first()
    if not item:
        raise NotFound()
    place = {PROJECT: item.project_id}
    if not access.can(user.id, PROJECT_ITEMS_WRITE, place):
        raise Refused()

    visible, editable = field_access.visible_fields(user.id, place), field_access.editable_ids(user.id, place)
    wrong = {id: "not_editable" if id in visible else "unknown_field" for id in raw if id not in editable}
    wrong |= _closed_items(user.id, {id: raw[id] for id in raw if id in editable and visible[id].type == "relation"})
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


def _closed_items(user_id, given):
    """The code for each related item that the person may not open. What is no ID at all is left to `values.set`."""
    wanted = {}
    for field_id, raw in given.items():
        with suppress(fields.Bad):
            if id := fields.clean("relation", raw):
                wanted[field_id] = id
    open_ids = access.visible_issue_ids(user_id, {*wanted.values()}) if wanted else ()
    return {field_id: "unknown_item" for field_id, id in wanted.items() if id not in open_ids}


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


def _files(ids):
    """A file that was deleted from the item is missing."""
    rows = FileAsset.objects.filter(id__in=ids, is_deleted=False).values_list("id", "attributes")
    return {
        str(id): {"id": str(id), "name": attributes.get("name", ""), "size": attributes.get("size", 0)}
        for id, attributes in rows
    }
