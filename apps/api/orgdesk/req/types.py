# SPDX-License-Identifier: AGPL-3.0-only

"""Request types: a form that is written as a draft and published in numbered versions, and the people it is for.

Each function that changes a type takes the `ch` of an open `changes.change` block. Texts are `{"en": …, "ar": …}`.
Whether the caller may manage the types of the department is asked by the view.
"""

from datetime import timedelta

from django.utils import timezone

from orgdesk.core import audit, i18n
from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.core.permissions import DEPARTMENT, DEPT_REQUESTS_RESOLVE
from orgdesk.items import fields
from orgdesk.org import access, audience
from orgdesk.org.access import reach, usage
from orgdesk.org.models import AudienceEntry
from orgdesk.req import chain
from orgdesk.req.models import RequestType, TypeVersion

State = RequestType.State

MOST_SECTIONS, MOST_QUESTIONS, MOST_OPTIONS = 20, 100, 50
LONGEST_TEXT = 255

# Who can request, resolve and view, and where each list is kept.
LISTS = {"requesters": "requester_audience", "resolvers": "resolver_audience", "viewers": "viewer_audience"}

# `parts` names what changed. Of a list its audience is recorded, of a text nothing.
audit.register_action("request_type.created", "request_type")
audit.register_action("request_type.changed", "request_type", keys=("parts", "admins_can_read", *LISTS))
audit.register_action("request_type.published", "request_type", keys=("version",))
audit.register_action("request_type.retired", "request_type")
audit.register_action("request_type.deleted", "request_type")


def create(ch, department, name, icon):
    """A draft without questions and without people."""
    _check_name(name)
    item_type = fields.create_type(department, name["en"], name["ar"], icon)
    type = RequestType.objects.create(item_type=item_type, department=department)
    _record(ch, "request_type.created", type)
    return type


def update(ch, type, *, name=None, icon=None, admins_can_read=None):
    """What applies at once and is no list. What is not given stays as it is."""
    item_type, parts, before, after = type.item_type, [], {}, {}
    old_name, old_icon = _name(type), item_type.issue_type.logo_props
    if name not in (None, old_name):
        _check_name(name)
        parts.append("name")
    if icon not in (None, old_icon):
        parts.append("icon")
    if parts:
        new_name = name or old_name
        fields.update_type(item_type, new_name["en"], new_name["ar"], icon or old_icon)
    if admins_can_read not in (None, type.admins_can_read):
        parts.append("admins_can_read")
        before["admins_can_read"], after["admins_can_read"] = type.admins_can_read, admins_can_read
        type.admins_can_read = admins_can_read
    _save_changed(ch, type, parts, before, after)


def save_draft(ch, type, draft):
    """Replace the draft. Every new question gets its field and every new option its row, and the draft their IDs."""
    if draft == type.draft:
        return
    if problems := _problems(draft):
        raise Invalid("invalid_draft", {"problems": problems}, message_key="request_types.invalid_draft")
    synced = iter(fields.sync_questions(type.item_type, questions_of(draft)))
    sections = [
        {**section, "questions": [next(synced) for _ in section["questions"]]} for section in draft["form"]["sections"]
    ]
    type.draft = {"form": {"sections": sections}, "chain": draft["chain"]}
    if _is_recorded(ch.actor, type):
        type.save()
    else:
        _save_changed(ch, type, ["draft"])


def set_people(ch, type, requesters=None, resolvers=None, viewers=None):
    """Who is on each list, as entries of an audience. A list that is not given stays as it is."""
    given = {"requesters": requesters, "resolvers": resolvers, "viewers": viewers}
    before, after = {}, {}
    for name, entries in given.items():
        if entries is None:
            continue
        old, new = getattr(type, f"{LISTS[name]}_id"), audience.make(entries) if entries else None
        if old != (new and new.id):
            before[name], after[name] = old, new and new.id
            setattr(type, LISTS[name], new)
    _save_changed(ch, type, list(after), before, after)


def publish(ch, type):
    """Make the draft the next version. A retired type is open again."""
    if problems := _missing(type):
        raise Invalid("cannot_publish", {"problems": problems}, message_key="request_types.cannot_publish")
    last = type.current_version
    type.current_version = TypeVersion.objects.create(
        type=type, number=last.number + 1 if last else 1, definition=_as_version(type.draft), published_by=ch.actor.id
    )
    type.state = State.PUBLISHED
    type.save()
    _record(ch, "request_type.published", type, after={"version": type.current_version.number})


def retire(ch, type):
    """Nobody can send it any more. Requests already sent go on."""
    if type.state == State.DRAFT:
        raise Conflict("type_not_published", message_key="request_types.type_not_published")
    if type.state == State.PUBLISHED:
        type.state = State.RETIRED
        type.save()
        _record(ch, "request_type.retired", type)


def delete(ch, type):
    """The audiences stay, because others may share them."""
    if type.current_version:
        raise Conflict("type_was_published", message_key="request_types.type_was_published")
    _record(ch, "request_type.deleted", type)
    type.delete()
    fields.delete_type(type.item_type)


def resolvers(type):
    """The IDs of those who resolve its requests. The role makes a person eligible, the list decides."""
    there = {DEPARTMENT: type.department_id}
    return audience.members(type.resolver_audience) & access.holders(DEPT_REQUESTS_RESOLVE, there)


def submittable_by(user_id):
    return RequestType.objects.filter(state=State.PUBLISHED, requester_audience__in=audience.audiences_of(user_id))


def definition(type):
    """`{"form", "chain", "targets"}` of the current version, or None before the first."""
    return type.current_version and type.current_version.definition


def has_unpublished_changes(type):
    return type.current_version is not None and definition(type) != _as_version(type.draft)


def _as_version(draft):
    return {"form": draft["form"], "chain": draft["chain"], "targets": None}


def _name(type):
    return {"en": type.item_type.name_en, "ar": type.item_type.name_ar}


def _is_empty(texts):
    return not any(text.strip() for text in texts.values())


def _check_name(name):
    if _is_empty(name):
        raise Invalid("no_name", message_key="request_types.no_name")


def questions_of(definition):
    """Those of a draft or a version, in the order of the form."""
    return [question for section in definition["form"]["sections"] for question in section["questions"]]


def _problems(draft):
    """What keeps a draft from being saved. Empty texts do not: a draft is saved while it is being written."""
    sections, questions = draft["form"]["sections"], questions_of(draft)
    steps = draft["chain"]["steps"]
    problems = []

    def refuse(code, rows):
        problems.extend({"key": row["key"], "code": code} for row in rows)

    refuse("too_many_sections", sections[MOST_SECTIONS:])
    refuse("too_many_questions", questions[MOST_QUESTIONS:])
    refuse("too_many_options", [question for question in questions if len(question["options"]) > MOST_OPTIONS])
    refuse("too_many_steps", steps[chain.MOST_STEPS :])
    refuse("unknown_type", [question for question in questions if question["type"] not in fields.BASIC_TYPES])
    seen = set()
    for row in (*sections, *questions, *(option for question in questions for option in question["options"]), *steps):
        if row["key"] in seen:
            refuse("key_used_twice", [row])
        seen.add(row["key"])
        texts = [text for name in ("title", "label", "help", "name") for text in row.get(name, {}).values()]
        if any(len(text) > LONGEST_TEXT for text in texts):
            refuse("too_long", [row])
    return problems


def _missing(type):
    """What keeps a draft from being published."""
    questions = questions_of(type.draft)
    problems = [
        {"code": code}
        for code, is_missing in {
            "no_name": _is_empty(_name(type)),
            "no_resolver": not resolvers(type),
            "empty_form": not questions,
        }.items()
        if is_missing
    ]
    for question in questions:
        problems += [
            {"code": "empty_label", "key": row["key"]}
            for row in (question, *question["options"])
            if _is_empty(row["label"])
        ]
        if question["type"] == "dropdown" and not question["options"]:
            problems.append({"code": "dropdown_without_options", "key": question["key"]})
    steps = type.draft["chain"]["steps"]
    problems += chain.missing(steps)
    if steps:
        # Until TK-113 makes requests wait, a request would go past its approvers.
        problems.append({"code": "steps_not_ready"})
    return problems


def _save_changed(ch, type, parts, before=None, after=None):
    if parts:
        type.save()
        _record(ch, "request_type.changed", type, before=before or None, after={"parts": parts} | (after or {}))


def _is_recorded(actor, type):
    """The page saves every few seconds while somebody writes. One entry an hour tells who worked on the form."""
    return AuditEntry.objects.filter(
        action="request_type.changed",
        target_type="request_type",
        target_id=str(type.id),
        actor_id=actor.id,
        after={"parts": ["draft"]},
        at__gt=timezone.now() - timedelta(hours=1),
    ).exists()


def _record(ch, action, type, **entry):
    ch.audit(action, target_id=type.id, department_id=type.department_id, **entry)


def _lists_with(audiences):
    """As reach. A place on a list counts before the type is published and before the person has the role, because both
    may follow."""
    return {
        reach.Part(kind, type_id, (DEPARTMENT, department_id))
        for kind, column in (("resolves", LISTS["resolvers"]), ("views", LISTS["viewers"]))
        for type_id, department_id in RequestType.objects.filter(**{f"{column}__in": audiences}).values_list(
            "id", "department_id"
        )
    }


reach.register_provider("request_types", lambda user_id: _lists_with(audience.audiences_of(user_id)))
# Who is on a list by name stays there after leaving the group that is on it too.
reach.register_provider(
    "request_types_by_name",
    lambda user_id: _lists_with(AudienceEntry.objects.filter(user=user_id).values("audience")),
)


@usage.register_source
def _uses(group):
    """One line for each kind of list in a department. Which types it has is for those who manage them."""
    for name, column in LISTS.items():
        types = RequestType.objects.filter(**{f"{column}__entries__group": group})
        for department_id in types.values_list("department_id", flat=True).distinct():
            yield {
                "kind": "request_type",
                "place": {DEPARTMENT: department_id},
                "role": i18n.t(f"request_types.group_is_for.{name}"),
            }
