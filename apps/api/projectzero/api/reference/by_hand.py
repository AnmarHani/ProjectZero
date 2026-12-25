# SPDX-License-Identifier: AGPL-3.0-only

"""What neither a serializer nor an answer shows: the bodies that a view takes apart by itself, and what the
parameters mean. Texts are in `guide/parameters.json`, in both languages:

    {"order_by": {"en": …, "ar": …, "schema": …}, "GET people/{user_id}/activity": {"project": {…}}}

An entry below an address wins over the one that holds for all of them. `guide/examples.json` has bodies that work.
"""

import json
from functools import cache

from projectzero.api.reference import bodies
from projectzero.api.reference.notes import FOLDER
from projectzero.ins import spec
from projectzero.org.tokens.outside import INSIDE

_TEXT, _DATE, _UUID = {"type": "string"}, {"type": "string", "format": "date"}, bodies.UUID
_IDS = {"type": "array", "items": _UUID}
_PROJECT = "projects/{project_id}"
_ITEM = f"{_PROJECT}/work-items/{{work_item_id}}"
_RELATIONS = (
    *("blocking", "blocked_by", "relates_to", "duplicate", "start_before", "start_after"),
    *("finish_before", "finish_after", "implements", "implemented_by"),
)
_PICTURES = {"type": "string", "enum": ["image/jpeg", "image/png", "image/webp", "image/jpg", "image/gif"]}


def _object(required=(), **fields):
    return {"type": "object", "properties": fields} | ({"required": list(required)} if required else {})


def _file(kind=_PICTURES, **more):
    fields = {"name": _TEXT, "type": kind, "size": {"type": "integer", "minimum": 1}, **more}
    return _object([name for name in fields if name != "entity_identifier"], **fields)


def _choice(*values):
    return {"type": "integer" if isinstance(values[0], int) else "string", "enum": list(values)}


_POINTS = {"type": "array", "items": _object(["key", "value"], id=_UUID, key={"type": "integer"}, value=_TEXT)}
_ESTIMATE = _object(name=_TEXT, type=_choice("categories", "points", "time"))
_MOMENT = {"type": "string", "format": "date-time"}
_NUMBER_OR_TEXT = {"type": ["number", "string"]}
# A level, 5, 15 or 20, or the ID of a role.
_ROLE = {"type": ["integer", "string"]}
_OBJECT = {"type": "object"}
_PLACE = _object(
    organization={"type": "boolean", "enum": [True]}, department=_UUID, folder=_UUID, project=_UUID, type=_UUID
)
_OWN_PLACE = _object(project=_UUID, department=_UUID)
_SHARING = _object(
    ["sharing"],
    sharing=_choice("private", "everyone", "audience"),
    audience={"type": "array", "items": _object(["kind"], kind=_choice("person", "team", "department"), id=_UUID)},
)
_GRAPH = _object(
    ["nodes", "edges"],
    nodes={
        "type": "array",
        "items": _object(
            ["id", "kind"],
            id=_TEXT,
            kind=_TEXT,
            name=_TEXT,
            x={"type": "number"},
            y={"type": "number"},
            params=_OBJECT,
            on_error=_choice("stop", "continue", "path"),
            retry=_object(times={"type": "integer"}, seconds={"type": "integer"}),
            off={"type": "boolean"},
            note=_TEXT,
        ),
    },
    edges={"type": "array", "items": _object(["from", "port", "to"], **{"from": _TEXT, "port": _TEXT, "to": _TEXT})},
)
_RULE = {
    "name": _TEXT,
    "trigger": _OBJECT,
    "conditions": _OBJECT,
    "actions": {"type": "array", "items": _OBJECT},
    "state": _choice("on", "paused", "off"),
}
_TIME = {"entry_date": _DATE, "minutes": {"type": "integer", "minimum": 1}, "note": _TEXT}
_DAY = {"type": ["string", "null"], "format": "date"}
_TIMELINE = {
    "ids": _IDS,
    "from": _UUID,
    "to": _UUID,
    "type": _choice("FS", "SS", "FF", "SF"),
    "delay": {"type": "integer", "minimum": 0},
    "id": _UUID,
    "start_date": _DAY,
    "target_date": _DAY,
    "previous": _object(["start_date", "target_date"], start_date=_DAY, target_date=_DAY),
    "cascade": _TEXT,
}
_ACCEPTED = _object(
    ["name"], name=_TEXT, description_html=_TEXT, priority=_choice("urgent", "high", "medium", "low", "none")
)

# A draft takes these like a work item.
_IN = {"cycle_id": _UUID, "module_ids": _IDS}

BODIES = {
    f"POST {_PROJECT}/work-items/archive-several": _object(["issue_ids"], issue_ids=_IDS),
    f"DELETE {_PROJECT}/work-items/delete-several": _object(["issue_ids"], issue_ids=_IDS),
    f"POST {_PROJECT}/work-items/dates": _object(
        ["updates"],
        updates={"type": "array", "items": _object(["id"], id=_UUID, start_date=_DATE, target_date=_DATE)},
    ),
    f"POST {_PROJECT}/cycles/date-check": _object(
        ["start_date", "end_date"], start_date=_DATE, end_date=_DATE, cycle_id=_UUID
    ),
    f"POST {_PROJECT}/cycles/{{cycle_id}}/work-items": _object(["issues"], issues=_IDS),
    f"POST {_PROJECT}/cycles/{{cycle_id}}/transfer": _object(["new_cycle_id"], new_cycle_id=_UUID),
    f"POST {_PROJECT}/modules/{{module_id}}/work-items": _object(["issues"], issues=_IDS),
    f"POST {_ITEM}/modules": _object(modules=_IDS, removed_modules=_IDS),
    f"POST {_ITEM}/sub-items": _object(["sub_issue_ids"], sub_issue_ids=_IDS),
    f"POST {_ITEM}/relations": _object(["relation_type", "issues"], relation_type=_choice(*_RELATIONS), issues=_IDS),
    f"POST {_ITEM}/relations/remove": _object(["related_issue"], related_issue=_UUID),
    f"POST {_ITEM}/attachments": _file(_TEXT),
    f"POST {_PROJECT}/files": _file(
        entity_type=_choice("ISSUE_DESCRIPTION", "COMMENT_DESCRIPTION", "PAGE_DESCRIPTION"),
        entity_identifier=_UUID,
    ),
    "POST files": _file(
        entity_type=_choice("WORKSPACE_LOGO", "PROJECT_COVER", "DRAFT_ISSUE_DESCRIPTION"), entity_identifier=_UUID
    ),
    "POST me/files": _file(entity_type=_choice("USER_AVATAR", "USER_COVER")),
    f"POST {_PROJECT}/docs/{{doc_id}}/access": _object(["access"], access=_choice(0, 1)),
    f"PATCH {_PROJECT}/docs/{{doc_id}}/content": _object(["description_html"], description_html=_TEXT),
    f"POST {_PROJECT}/intake": _object(["issue"], issue=_ACCEPTED),
    f"PATCH {_PROJECT}/intake/{{work_item_id}}": _object(
        status=_choice(-2, -1, 0, 1, 2),
        snoozed_till={"type": ["string", "null"], "format": "date-time"},
        duplicate_to={**_UUID, "type": ["string", "null"]},
        issue=_object(**_ACCEPTED["properties"]),
    ),
    f"POST {_PROJECT}/estimates": _object(["estimate", "estimate_points"], estimate=_ESTIMATE, estimate_points=_POINTS),
    f"PATCH {_PROJECT}/estimates/{{estimate_id}}": _object(
        ["estimate_points"], estimate=_ESTIMATE, estimate_points=_POINTS
    ),
    f"POST {_PROJECT}/estimates/{{estimate_id}}/points": _object(
        ["key", "value"], key={"type": "integer", "minimum": 1}, value=_TEXT
    ),
    f"DELETE {_PROJECT}/estimates/{{estimate_id}}/points/{{point_id}}": _object(new_estimate_id=_UUID),
    f"POST {_PROJECT}/members": _object(
        members={"type": "array", "items": _object(["member_id", "role"], member_id=_UUID, role=_ROLE)},
        audience=_object(["kind", "id"], kind=_choice("person", "team", "department"), id=_UUID),
        role=_ROLE,
        reason=_TEXT,
    ),
    f"PUT {_PROJECT}/time/lock": _object(["locked_until"], locked_until={"type": ["string", "null"], "format": "date"}),
    "POST work-items/{work_item_id}/time": _object(["entry_date", "minutes"], **_TIME),
    "PATCH time/entries/{entry_id}": _object(**_TIME),
    "POST work-items/{work_item_id}/time/timer": _object(note=_TEXT),
    "POST time/timer/pause": _object(entry_id=_UUID),
    "POST time/timer/resume": _object(entry_id=_UUID),
    "POST time/timer/stop": _object(entry_id=_UUID, note=_TEXT),
    "PUT work-items/{work_item_id}/values": {"type": "object", "additionalProperties": {}},
    "PUT work-items/{work_item_id}/meeting": _object(
        starts_at=_MOMENT,
        ends_at=_MOMENT,
        place=_TEXT,
        join_url=_TEXT,
        people={"type": "array", "items": _object(["name"], name=_TEXT, email=_TEXT)},
    ),
    "POST timeline": _object(
        ["action"],
        action=_choice("read", "link", "unlink", "preview", "move"),
        **_TIMELINE,
    ),
    "POST dashboards/preview": _object(["kind", "spec"], kind=_choice(*spec.KINDS), spec=_OBJECT, filters=_OBJECT),
    "POST dashboards/{dashboard_id}/cards/{card_id}/data": _object(filters=_OBJECT, refresh={"type": "boolean"}),
    "POST automation/rules": _object(["place", "name", "trigger", "actions"], place=_OWN_PLACE, **_RULE),
    "PATCH automation/rules/{rule_id}": _object(updated_at=_MOMENT, **_RULE),
    "POST automation/flows": _object(place=_OWN_PLACE, name=_TEXT, description=_TEXT, graph=_GRAPH, example=_TEXT),
    "PATCH automation/flows/{flow_id}": _object(
        ["updated_at"], updated_at=_MOMENT, name=_TEXT, description=_TEXT, graph=_GRAPH
    ),
    "POST automation/flows/{flow_id}/publish": _object(["updated_at"], updated_at=_MOMENT, state=_choice("on", "off")),
    "POST automation/flows/{flow_id}/state": _object(
        ["state"], state=_choice("on", "paused", "off"), updated_at=_MOMENT
    ),
    "POST automation/flows/{flow_id}/versions/{number}/restore": _object(["updated_at"], updated_at=_MOMENT),
    "POST automation/flows/{flow_id}/test": _object(
        ["updated_at"],
        updated_at=_MOMENT,
        preview={"type": "boolean", "default": True},
        trigger=_TEXT,
        until=_TEXT,
        item=_UUID,
        input=_OBJECT,
    ),
    "POST automation/flows/{flow_id}/run": _object(trigger=_TEXT, input=_OBJECT),
    "POST automation/approvals/{approval_id}": _object(["approve"], approve={"type": "boolean"}, note=_TEXT),
    "PATCH me/notifications/{notification_id}": _object(
        ["snoozed_till"], snoozed_till={"type": ["string", "null"], "format": "date-time"}
    ),
    "POST me/notifications/mark-all-read": _object(
        type=_choice("all", "assigned", "created", "watching", "requests"),
        archived={"type": "boolean"},
        snoozed={"type": "boolean"},
    ),
}
# A test sends the same body to every address of a project. These do not look at it.
BODY_IGNORED = {f"DELETE {_PROJECT}", f"POST {_PROJECT}/archive"}
# These take a form with a file (`multipart/form-data`): the serializer that checks it, or what is in it.
_ANY_FILE = {"type": "string", "format": "binary"}
FORMS = {
    f"POST {_PROJECT}/imports": _object(["file"], file=_ANY_FILE),
    "POST forms/import": "projectzero.forms.views_import:SheetFile",
    "POST forms/import/look": "projectzero.forms.views_import:SheetFile",
    "POST forms/{form_id}/pictures": "projectzero.forms.views_forms:Upload",
    "PUT clients/{client_id}/logo": _object(["logo"], logo=_ANY_FILE),
}
# What a view takes besides the fields of its serializer.
ADDED = {
    f"PATCH {_PROJECT}": {"inbox_view": {"type": "boolean"}},
    f"POST {_PROJECT}/docs": {"description_html": _TEXT},
    f"PATCH {_PROJECT}/members/{{membership_id}}": {"role": _ROLE},
    f"POST {_PROJECT}/views": {"pz": _SHARING},
    f"PATCH {_PROJECT}/views/{{view_id}}": {"pz": _SHARING},
    f"PUT {_PROJECT}/views/{{view_id}}": {"pz": _SHARING},
    "POST organization-views": {"pz": _SHARING},
    "PATCH organization-views/{view_id}": {"pz": _SHARING},
    "PUT organization-views/{view_id}": {"pz": _SHARING},
    "POST me/drafts": {"project_id": _UUID, **_IN},
    "PATCH me/drafts/{draft_id}": {"project_id": _UUID, **_IN},
    "POST me/drafts/{draft_id}/publish": _IN,
    "POST me/favorites": {"project_id": _UUID},
    "POST labels": {"place": _PLACE},
    "PUT departments/{department_id}/rate": {"amount": {"type": ["null", "number", "string"]}},
}
# Fields that a serializer takes as they come.
NAMED = {
    "place": _PLACE,
    "scope": _PLACE,
    "amount": _NUMBER_OR_TEXT,
    "version": {"type": ["integer", "string"]},
    "logo_props": _object(
        ["in_use"],
        in_use=_choice("icon", "emoji"),
        icon=_object(["name"], name=_TEXT, color=_TEXT),
        emoji=_object(["value"], value=_TEXT),
    ),
    **dict.fromkeys(
        (
            *("filters", "rich_filters", "display_filters", "display_properties", "only_when"),
            *("draft", "spec", "targets", "theme"),
        ),
        _OBJECT,
    ),
}
# A serializer takes these, but they do nothing here, or another field or address does it better.
_NOT_OF_PROJECTS = {
    *("description_text", "description_html", "emoji", "icon_prop", "cover_image", "archived_at", "intake_view"),
    "is_issue_type_enabled",
}
_NOT_OF_ITEMS = {"point", "state", "parent", "is_draft", "completed_at"}
_NOT_OF_COMMENTS = {"comment_stripped", "attachments", "description", "actor", "parent", "edited_at", "access"}
_NOT_OF_VIEWS = {"filters", "query", "archived_at", "deleted_at", "access"}
_NOT_OF_STICKIES = {"description", "created_by", "updated_by"}
UNTOLD = {
    "POST projects": _NOT_OF_PROJECTS,
    f"PATCH {_PROJECT}": _NOT_OF_PROJECTS,
    f"POST {_PROJECT}/work-items": _NOT_OF_ITEMS,
    f"PATCH {_ITEM}": _NOT_OF_ITEMS,
    "POST me/drafts": _NOT_OF_ITEMS,
    "PATCH me/drafts/{draft_id}": _NOT_OF_ITEMS,
    "POST me/drafts/{draft_id}/publish": _NOT_OF_ITEMS,
    f"POST {_ITEM}/comments": _NOT_OF_COMMENTS,
    f"PATCH {_ITEM}/comments/{{comment_id}}": _NOT_OF_COMMENTS,
    f"POST {_ITEM}/links": {"metadata"},
    f"PATCH {_ITEM}/links/{{link_id}}": {"metadata"},
    f"POST {_PROJECT}/modules/{{module_id}}/links": {"metadata"},
    f"PATCH {_PROJECT}/modules/{{module_id}}/links/{{link_id}}": {"metadata"},
    **{
        f"{method} {address}": _NOT_OF_VIEWS
        for method, one in (("POST", ""), ("PUT", "/{view_id}"), ("PATCH", "/{view_id}"))
        for address in (f"{_PROJECT}/views{one}", f"organization-views{one}")
    },
    "POST me/stickies": _NOT_OF_STICKIES,
    "PATCH me/stickies/{sticky_id}": _NOT_OF_STICKIES,
    "POST me/quick-links": {"metadata", "created_by", "updated_by", "project"},
    "PATCH me/quick-links/{link_id}": {"metadata", "created_by", "updated_by", "project"},
    "PATCH me/account": {
        *("last_login", "avatar", "cover_image", "is_password_expired", "is_password_reset_required", "bot_type"),
        *("is_email_valid", "masked_at"),
    },
    "PATCH me/profile": {
        *("is_tour_completed", "onboarding_step", "use_case", "role", "is_onboarded", "last_workspace_id", "goals"),
        *("billing_address_country", "billing_address", "has_billing_address", "company_name", "product_tour"),
        *("is_mobile_onboarded", "mobile_onboarding_step", "mobile_timezone_auto_set", "is_navigation_tour_completed"),
        *("has_marketing_email_consent", "is_subscribed_to_changelog"),
    },
    # No list has a doc that lies below another one.
    f"POST {_PROJECT}/docs": {"parent", "label_ids", "project_ids"},
    f"PATCH {_PROJECT}/docs/{{doc_id}}": {"parent", "description_html", "label_ids", "project_ids"},
    # The assistant writes only for people.
    "POST forms": {"description"},
}
# Plane's older way to filter work items. `filters` does all of it.
_OLDER_FILTERS = {
    *("assignees", "completed_at", "created_at", "created_by", "cycle", "estimate_point", "field_group"),
    *("field_sub_group", "inbox_status", "intake_status", "labels", "logged_by", "mentions", "module"),
    *("name", "parent", "priority", "start_date", "start_target_date", "state", "state_group"),
    *("sub_issue", "subscriber", "target_date", "type", "updated_at"),
}
_MOVE = {"token", "status_map", "reason"}
# Parameters that a view looks for without a use for a program. The framework asks for `format` on every call, and
# `expand` adds what the answers have anyway.
UNSAID = {
    # It is there to be refused.
    "GET dashboards": {"project"},
    "GET docs": {"page"},
    "GET forms/{form_id}/answers": {"format", "offset"},
    "GET places/preview": _MOVE,
    f"GET {_PROJECT}/states": {"grouped"},
    "GET views": {"page", "workspace"},
    "GET organization": {"search", "owner"},
    "PATCH organization": {"owner"},
    "PATCH members/{membership_id}": {"include_inactive"},
    # Every row at once, so it does not matter how the workload is cut into days.
    **dict.fromkeys(("GET workload/without-dates", "GET workload/without-estimate"), {"by", "period"}),
    **{
        f"GET {address}": _OLDER_FILTERS
        for address in (
            *("me/drafts", "people/{user_id}/stats", "people/{user_id}/work-items", "work-items"),
            *(f"{_PROJECT}/{path}" for path in ("archived-work-items", "work-items", "cycles/{cycle_id}/work-items")),
            *(f"{_PROJECT}/{path}" for path in ("modules/{module_id}/work-items", "work-items/detailed")),
            *(f"{_PROJECT}/work-items/several", f"{_PROJECT}/intake"),
        )
    },
}
_NEVER_SAID = {"format", "expand"}


def unsaid(key):
    # With one row there is nothing to look for and nothing to sort.
    is_about_one = not key.startswith("GET ") or key.endswith("}")
    of_lists = {"search", "order_by"} if is_about_one else set()
    return INSIDE | _NEVER_SAID | of_lists | UNSAID.get(key, set())


EXAMPLES = json.loads((FOLDER / "examples.json").read_text(encoding="utf-8"))
# They never do the same thing twice for one key.
ONCE = {
    "POST requests/{request_id}/submit",
    "POST requests/{request_id}/resubmit",
    "POST templates/{template_id}/runs",
}


@cache
def _texts():
    return json.loads((FOLDER / "parameters.json").read_text(encoding="utf-8"))


def _known(key, name):
    return _texts().get(key, {}).get(name) or _texts().get(name)


def about(name, key=None):
    known = _known(key, name)
    return known and {locale: known[locale] for locale in ("en", "ar")}


def query(key, seen):
    """The parameters after the path, and the header of the addresses in `ONCE`."""
    checked = {}
    for name, of_what, many, _ in seen["checked"]:
        if of_what == "query" and not many:
            shape = bodies.of_name(name)
            needed = shape.get("required", ())
            checked |= {field: (one, field in needed) for field, one in shape["properties"].items()}
    names = {*checked, *seen["asked"]} - unsaid(key) | set(_texts().get(key) or {})
    found = []
    for name in sorted(names):
        known = _known(key, name)
        if name not in checked and known is None:
            continue
        shape, needed = checked.get(name, ({"type": "string"}, False))
        known = known or {}
        shape, needed = known.get("schema") or shape, known.get("required", needed)
        found.append({"name": name, "in": "query", "required": needed, "schema": shape, "about": about(name, key)})
    if key in ONCE:
        found.append(
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": False,
                "schema": {"type": "string", "maxLength": 64},
                "about": about("Idempotency-Key"),
            }
        )
    return found
