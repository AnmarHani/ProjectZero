# SPDX-License-Identifier: AGPL-3.0-only

"""Reading the log without learning more than one may.

    rows = read.entries(viewer, {"action": "grant.created"})   # a queryset, the newest first
    read.shown(viewer, rows[:50], locale)                      # as the page and the export show them

An entry about a work item, a request or a project that the viewer may not open is `hidden`. It tells when, what, in
which place and the number. Entries about settings, people, roles and grants are shown in full.
"""

from functools import partial

from django.db.models import BooleanField, Case, Q, When

from projectzero.core import hooks, i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.core.permissions import DEPARTMENT, FOLDER, ORGANIZATION, PROJECT, TYPE

ITEM, REQUEST, PROJECT_ITSELF = "work_item", "request", "project"

# A request or a task of a later feature is known by its number, whatever its type is called.
ABOUT_AN_ITEM = (
    Q(target_type__in=(ITEM, PROJECT_ITSELF))
    | Q(private=True)
    | Q(target_ref__regex=r"-\d+$") & (Q(project_id__isnull=False) | Q(department_id__isnull=False))
)

# Nobody can open it any more, and the log is what is left of it: its number, who deleted it and why.
GONE = Q(action="request.purged")

# What a key of `before` and `after` holds, when that is not a plain value. A new key that holds IDs needs a line.
HOLDS = {
    "manager": "person",
    "manager_id": "person",
    "user_id": "person",
    "person": "person",
    "actor": "person",
    "asked_by": "person",
    "resolver": "person",
    "manages": "person",
    "stand_ins": "person",
    "stand_in_id": "person",
    "looks_after": "person",
    "responsible_id": "person",
    "requester_id": "person",
    "approver_ids": "person",
    "step_id": "approval_step",
    "owner": "person",
    "teams": "team",
    "team": "team",
    "groups": "team",
    "group": "team",
    "departments": "department",
    "department": "department",
    "folder": "folder",
    "folders": "folder",
    "project": "project",
    "projects": "project",
    "task": "work_item",
    "role": "role",
    "role_id": "role",
    "audience_id": "audience",
    "requesters": "audience",
    "resolvers": "audience",
    "viewers": "audience",
    "resolves": "request_type",
    "views": "request_type",
    "approves": "request_type",
    "type": "request_type",
    "request_type": "request_type",
    "kind": "setting",
    "because": "setting",
    "fields": "fields",
    "decision": "setting",
    "decision_id": "decision",
    "keys": "setting",
    "parts": "setting",
    "settings": "setting",
    "provider": "setting",
    "who": "setting",
    "capability": "setting",
    "capabilities": "setting",
    "connection_id": "ai_connection",
    "wrong": "setting",
    "action": "action",
    "status": "status",
    "left_out": "anything",
    "areas": "area",
}
# What something was called in older entries. They stay as they were written, and the things have kept their IDs.
RENAMED = {"group": "team"}
# Those whose names `org` can look up.
NAMED = {"person", "team", "department", "folder", "project", "request_type", "role", "audience"}


def entries(viewer, filters):
    """`filters` may have `actor`, `action`, `target`, `place`, `from`, `to` and `ip`. A `target` is a number such as
    "WEB-17", or a type and an ID such as "role:<id>".

    A hidden entry that came up under the name of a person would be known to be theirs. So a filter on what hidden
    entries do not tell leaves all of them out, before anything is counted.
    """
    projects, lent = hooks.call("readable", viewer.id, default=((), ()))
    can_open = Q(project_id__in=projects) | Q(target_id__in=[str(id) for id in lent])
    rows = AuditEntry.objects.order_by("-at", "-id").annotate(
        hidden=Case(
            When(~ABOUT_AN_ITEM | GONE, then=False),
            When(can_open, then=False),
            default=True,
            output_field=BooleanField(),
        )
    )
    target_type, _, target_id = filters.get("target", "").partition(":")
    if target_id or filters.keys() & {"actor", "ip"}:
        rows = rows.filter(hidden=False)
    if target_id:
        before = [old for old, new in RENAMED.items() if new == target_type]
        rows = rows.filter(target_type__in=[target_type, *before], target_id=target_id)
    elif target_type:
        rows = rows.filter(target_ref=target_type.upper())
    for kind, id in filters.get("place", {}).items():
        is_there = {"department_id": None, "project_id": None} if kind == ORGANIZATION else {f"{kind}_id": id}
        rows = rows.filter(**is_there)
    columns = {"actor": "actor_id", "action": "action", "ip": "ip", "from": "at__gte", "to": "at__lt"}
    return rows.filter(**{column: filters[name] for name, column in columns.items() if name in filters})


def shown(viewer, rows, locale):
    """These rows of `entries` as the viewer may read them. The same few queries for any number of them."""
    rows, wanted = list(rows), set()
    for row in rows:
        _entry(row, lambda *thing: wanted.add(thing), set(), locale)
    names = hooks.call("names_for_log", viewer.id, wanted, locale, default={})
    items = [row.target_id for row in rows if row.target_type in (ITEM, REQUEST) and not row.hidden]
    openable = {str(id) for id in hooks.call("visible_issue_ids", viewer.id, items, default=())}
    return [_entry(row, lambda *thing: names.get(thing), openable, locale) for row in rows]


def place_text(place, locale):
    return place["label"] or i18n.t(f"audit.thing.{place['kind']}", locale)


def _entry(row, name_of, openable, locale):
    """`name_of(kind, id)` gives a name, or None."""
    place = None
    if row.department_id or row.project_id:
        kind, id = (DEPARTMENT, row.department_id) if row.department_id else (PROJECT, row.project_id)
        place = {"kind": kind, "id": id, "label": name_of(kind, str(id))}
    told = {
        "id": row.id,
        "at": row.at,
        "action": row.action,
        "action_label": i18n.t(f"audit.action.{row.action}", locale),
        "place": place,
        "target_ref": row.target_ref,
        "redacted": row.hidden,
    }
    if row.hidden:
        return told
    before, after = (_values(values, name_of, locale) for values in (row.before, row.after))
    return told | {
        "actor": row.actor_id and {"id": row.actor_id, "display_name": row.actor_name},
        "sentence": _sentence(row, place, [*(before or ()), *(after or ())], name_of, locale),
        "ip": row.ip,
        "reason": row.reason,
        "before": before,
        "after": after,
        "ai_assisted": row.ai_assisted,
        "via": row.via,
        "can_open": row.target_type == PROJECT_ITSELF or row.target_id in openable,
    }


def _values(values, name_of, locale):
    if values is None:
        return None
    return [
        {"key": key, "label": _label(key, locale), "value": _text(key, value, name_of, locale)}
        for key, value in values.items()
    ]


def _sentence(row, place, values, name_of, locale):
    t = partial(i18n.t, locale=locale)
    target = ""
    if f"named.{row.target_type}" in i18n.catalogue(locale, "audit"):
        kind = RENAMED.get(row.target_type, row.target_type)
        name = kind in NAMED and name_of(kind, row.target_id) or row.target_ref
        target = t(f"audit.named.{row.target_type}", name=name) if name else t(f"audit.thing.{row.target_type}")
    separator = t("audit.separator")
    params = {
        "place": place and place_text(place, locale),
        **{each["key"]: as_line(each["value"], separator) for each in values if each["value"] is not None},
        # Last, because a value may have such a key too: an export is recorded with the person it was about.
        "actor": row.actor_name or t("audit.thing.system"),
        "target": target,
    }
    return i18n.catalogue(locale, "audit")[f"sentence.{row.action}"].format(**params)


def as_line(value, separator):
    return separator.join(value) if isinstance(value, list) else value


def _label(key, locale):
    """Plane's settings have their own names, and not each of them has a text."""
    return i18n.catalogue(locale, "audit").get(f"key.{key}", key)


def _text(key, value, name_of, locale):
    """What a value says to a person: a text, a list of texts, or None."""
    t = partial(i18n.t, locale=locale)
    holds = HOLDS.get(key)
    if holds == "fields":
        # Not even how many, because the reader may not know of each of them.
        return t("audit.thing.fields")
    if isinstance(value, list):
        return [_text(key, each, name_of, locale) for each in value]
    if isinstance(value, dict):
        return _line(value, name_of, locale)
    if value is None:
        return None
    if isinstance(value, bool):
        return t("audit.yes") if value else t("audit.no")
    if holds == "setting":
        return _label(value, locale)
    if holds == "action":
        return t(f"audit.action.{value}")
    if holds == "status":
        return t(f"queues.status.{value}")
    if holds == "area":
        area, _, level = value.partition(".")
        return t(f"tokens.may_{level}", area=t(f"tokens.areas.{area}.name"))
    if holds == "anything":
        found = [name_of(kind, value) for kind in ("team", "department", "person")]
        return next(filter(None, found), t("audit.thing.anything"))
    if holds:
        return holds in NAMED and name_of(holds, value) or t(f"audit.thing.{holds}")
    return str(value)


def _line(value, name_of, locale):
    """A value with parts: a place, a role in a place, a link, or what a person gained by their own change."""
    if ORGANIZATION in value:
        return i18n.t("audit.thing.organization", locale)
    if len(value) == 1:
        [(kind, id)] = value.items()
        if kind in (DEPARTMENT, FOLDER, PROJECT, TYPE):
            holds = HOLDS[kind]
            return name_of(holds, id) or i18n.t(f"audit.thing.{holds}", locale)
    kind = value.get("kind")
    parts = {kind if key == "id" else key: part for key, part in value.items() if key != "kind" and part}
    texts = [_text(key, part, name_of, locale) for key, part in parts.items()]
    separator = i18n.t("audit.separator", locale)
    line = separator.join(as_line(text, separator) for text in texts)
    return f"{_label(kind, locale)}: {line}" if kind else line
