# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What a setting of a step may hold, for each type of field.

The same function looks at a draft, where a part with `{{ }}` is left for later, and at the finished values just before
the step runs. It returns the value as the step gets it."""

import re
from dataclasses import dataclass
from datetime import datetime, time

from projectzero.auto import kinds, rules
from projectzero.auto.flow import connections, oauth, outside, scope, steps, texts, values
from projectzero.auto.registry import Bad
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items.status_models import GROUPS
from projectzero.org import access, people
from plane.db.models import State, User

GROUP = "group:"
OPERATORS = ("is", "is_not", "contains", "contains_not", "starts", "more", "less", "in", "empty", "not_empty")
WITHOUT_RIGHT = ("empty", "not_empty")
INPUTS = ("text", "long_text", "number", "date", "switch")
UNITS = {"minutes": 60, "hours": 3600, "days": 86400}
LONGEST_WAIT = 30 * 86400
CODE = re.compile(r"[A-Za-z0-9_]{1,20}-\d{1,9}")
_KEY = re.compile(r"[A-Za-z_][\w-]{0,39}", re.ASCII)
_EMAIL = re.compile(r"[^@\s,;<>\"]{1,64}@[^@\s,;<>\"]{1,190}\.[^@\s,;<>\".]{2,}")
_GOOGLE_FILE = re.compile(r"^https://docs\.google\.com/\S*?/d/([\w-]{20,200})|^([\w-]{20,200})$", re.ASCII)
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
_CODES = re.compile(r"[1-9*][0-9*]{2}", re.ASCII)

TEXTS = {
    "title": steps.Field("title", "text", required=True, templated=True),
    "text": steps.Field("text", "long_text", templated=True),
}
TYPES = {}


@dataclass
class At:
    place: dict
    user_id: object
    params: dict
    # The values are worked out: nothing in them is an expression any more.
    final: bool = False

    def later(self, field, value):
        return not self.final and field.templated and isinstance(value, str) and "{{" in value


def of_type(*names):
    def bind(fn):
        TYPES.update(dict.fromkeys(names, fn))
        return fn

    return bind


def problems(spec, node, place, user_id):
    """`(field, code)` for each setting that cannot stay as it is."""
    params, found = steps.params_of(spec, node, place), []
    at = At(place, user_id, params)
    for field in spec.fields_at(place):
        if field.key in params:
            try:
                _one(params[field.key], field, at)
            except Bad as bad:
                found.append((_dotted(field.key, bad.path), bad.code))
    if spec.check and not found:
        try:
            spec.check(place, user_id, params)
        except Bad as bad:
            found.append((bad.path or None, bad.code))
    return found


def finished(spec, node, place, user_id, find):
    """The settings with their values worked out and checked, ready for the step."""
    at = At(place, user_id, steps.params_of(spec, node, place), final=True)
    templated = {key: read(spec.field(key), value) for key, value in at.params.items() if spec.field(key).templated}
    # A test runs drafts that could not be published.
    if len(values.expressions(templated)) > values.MOST_EXPRESSIONS:
        raise Bad("too_many_expressions")
    addresses = {key: templated.pop(key) for key in list(templated) if spec.field(key).type == "url"}
    at.params |= values.render(templated, find)
    at.params |= {key: values.address(value, find) for key, value in addresses.items()}
    for key in at.params:
        try:
            at.params[key] = _one(at.params[key], spec.field(key), at)
        except Bad as bad:
            raise Bad(bad.code, _dotted(key, bad.path)) from None
    return at.params


def read(field, value):
    """JSON is read before the values are put in, so that nothing in them can become a part of it."""
    if not field or field.type != "json" or not isinstance(value, str) or not value.strip():
        return value
    return values.template(value)


def _one(value, field, at):
    is_text = field.type in ("text", "long_text")
    if field.type == "json" and value in ([], {}):
        return value
    if value in (None, "", [], {}) or isinstance(value, str) and not value.strip():
        # What was asked for and turns out empty is still a value: an empty list has no turns, and no case fits nothing.
        if field.required and not (at.final and field.keep):
            raise Bad("required")
        return "" if is_text and not field.keep else value or None
    # Only a text can say something about an expression that is still to come.
    if at.later(field, value) and not is_text:
        return value
    return TYPES[field.type](value, field, at)


def _dotted(key, path):
    return f"{key}.{path}" if path else key


@of_type("text", "long_text")
def _text(value, field, at):
    most = field.most or (255 if field.type == "text" else 10000)
    if field.keep and (at.final or isinstance(value, bool | int | float)):
        return value
    if at.final and field.templated:
        text = values.as_text(value)
        if field.type == "text":
            text = " ".join(text.split())
        return values.FILTERS["cut"][0](text, most)
    if not isinstance(value, str):
        raise Bad("bad_text")
    # What stands in an expression says nothing about the length of the result.
    if len(value) > (max(most, 4000) if at.later(field, value) else most):
        raise Bad("text_too_long")
    return value


@of_type("number")
def _number(value, field, at):
    found = values.plain(values.number(value)) if at.final and field.templated else value
    if not isinstance(found, int | float) or isinstance(found, bool):
        raise Bad("not_a_number")
    if field.least is not None and found < field.least or field.most is not None and found > field.most:
        raise Bad("out_of_range")
    return found


@of_type("switch")
def _switch(value, field, at):
    if not isinstance(value, bool):
        raise Bad("bad_value")
    return value


@of_type("choice")
def _choice(value, field, at):
    # Choices that come from somewhere else are looked at by the `check` of the step.
    if value not in field.options if field.options else not isinstance(value, str):
        raise Bad("bad_value")
    return value


@of_type("choices")
def _choices(value, field, at):
    if not isinstance(value, list) or not set(map(str, value)) <= set(field.options):
        raise Bad("bad_value")
    return value


@of_type("people")
def _people(value, field, at):
    """Everybody is `{"person": id}`, one of `"assignees"`, `"creator"`, `"starter"` or, where it may be, an address."""
    entries, found = value if isinstance(value, list) else [value], []
    if len(entries) > 100:
        raise Bad("too_many")
    for entry in entries:
        # An expression in the list can give a list.
        for each in entry if at.final and isinstance(entry, list) else [entry]:
            if each in (None, ""):
                continue
            found.append(each if at.later(field, each) else _person(each, field))
    ids = {str(each["person"]) for each in found if isinstance(each, dict)}
    known = people.active()
    if PROJECT in at.place and not at.final and not field.emails:
        known = known.filter(id__in=kinds.members(at.place, assignable=field.assignable).values("member_id"))
    if known.filter(id__in=ids).count() != len(ids):
        raise Bad("unavailable")
    if not found and field.required:
        raise Bad("required")
    addresses = {each.lower() for each in found if isinstance(each, str) and "@" in each and "{{" not in each}
    if addresses and not OrgSettings.get().automation_email_outside:
        if addresses - set(people.active().filter(email__in=addresses).values_list("email", flat=True)):
            raise Bad("not_allowed_here")
    return list({str(each): each for each in found}.values())


def _person(entry, field):
    if entry in ("assignees", "creator", steps.STARTER):
        return entry
    if id := scope.uuid_of(entry):
        return {"person": str(id)}
    address = (entry.get("email") if isinstance(entry, dict) else entry) or ""
    if not isinstance(address, str) or not _EMAIL.fullmatch(address.strip()):
        raise Bad("unavailable")
    if field.emails:
        return address.strip()
    if person := User.objects.filter(email__iexact=address.strip(), is_active=True).first():
        return {"person": str(person.id)}
    raise Bad("unavailable")


@of_type("project")
def _project(value, field, at):
    id = scope.uuid_of(value)
    if not id or not kinds.projects(at.user_id, PROJECT_ITEMS_WRITE).filter(id=id).exists():
        raise Bad("unavailable")
    return str(id)


@of_type("where")
def _where(value, field, at):
    return scope.check_where(value, at.place, at.user_id)


@of_type("status")
def _status(value, field, at):
    """One status of one project, or `group:<group>` for the first one of that group in whatever project it is."""
    return _statuses([value.get("id") if isinstance(value, dict) else value], field, at)[0]


@of_type("statuses")
def _statuses(value, field, at):
    if not isinstance(value, list) or len(value) > 100 or not all(isinstance(each, str) for each in value):
        raise Bad("bad_value")
    ids = {scope.uuid_of(each) for each in value if not each.startswith(GROUP)}
    if not {each.removeprefix(GROUP) for each in value if each.startswith(GROUP)} <= set(GROUPS) or None in ids:
        raise Bad("unavailable")
    where = [at.place[PROJECT]] if PROJECT in at.place else access.readable(at.user_id)[0]
    # A flow may write to other projects too, so the project of the step comes first.
    if project := scope.uuid_of(at.params.get("project")):
        where = [project]
    if State.objects.filter(id__in=ids, project__in=where, is_triage=False).count() != len(ids):
        raise Bad("unavailable")
    return value


@of_type("field")
def _field(value, field, at):
    if value in field.options:
        return value
    if not isinstance(value, str) or not value.startswith(kinds.PREFIX):
        raise Bad("unavailable")
    if value.removeprefix(kinds.PREFIX) not in scope.fields(at.user_id, at.place):
        raise Bad("unavailable")
    return value


@of_type("changes")
def _changes(value, field, at):
    """`[{"key", "value"}]`. Whoever writes a value checks it again for the project that it goes to."""
    if not isinstance(value, list) or not all(isinstance(each, dict) for each in value):
        raise Bad("bad_value")
    if len(value) > 20:
        raise Bad("too_many")
    if len({str(each.get("key")) for each in value}) != len(value):
        raise Bad("twice")
    visible = scope.fields(at.user_id, at.place)
    return [_change(each, field, at, visible, i) for i, each in enumerate(value)]


def _change(change, field, at, visible, i):
    key, new = change.get("key"), change.get("value")
    if key in (None, ""):
        raise Bad("required", f"{i}.key")
    if not isinstance(key, str):
        raise Bad("unavailable", f"{i}.key")
    if key in TEXTS and key in field.options:
        try:
            return {"key": key, "value": _one(new, TEXTS[key], at)}
        except Bad as bad:
            raise Bad(bad.code, f"{i}.value") from None
    custom = key.removeprefix(kinds.PREFIX)
    if key not in field.options and (custom == key or custom not in visible):
        raise Bad("unavailable", f"{i}.key")
    if not at.final and not at.later(field, new):
        loose = {"custom": lambda *_, **__: visible[custom], "check_people": lambda *_, **__: None}
        try:
            kinds.set_field({"key": key, "value": new}, at.place, at.user_id, **({} if PROJECT in at.place else loose))
        except Bad as bad:
            raise Bad(bad.code, f"{i}.{bad.path}") from None
    return {"key": key, "value": new}


@of_type("answers")
def _answers(value, field, at):
    """`{question: value}` for a form. Its step knows the questions, and checks each value."""
    if not isinstance(value, dict) or not all(scope.uuid_of(key) for key in value):
        raise Bad("bad_value")
    if len(value) > 200:
        raise Bad("too_many")
    return value


@of_type("labels")
def _labels(value, field, at):
    entries = value if isinstance(value, list) else [value]
    found = []
    for entry in entries:
        for each in entry if at.final and isinstance(entry, list) else [entry]:
            each = each.get("name") if isinstance(each, dict) else each
            if not isinstance(each, str) or len(each) > 255:
                raise Bad("bad_value")
            found += [each.strip()] if each.strip() else []
    if len(found) > 50:
        raise Bad("too_many")
    return found


@of_type("conditions")
def _conditions(value, field, at):
    if not isinstance(value, dict):
        raise Bad("bad_condition")
    try:
        rules.check_conditions(value, at.place, at.user_id, about_request=at.params.get("about") == "request")
    except Bad as bad:
        code = bad.code if texts.is_known(bad.code) else "bad_condition"
        raise Bad(code, bad.path.removeprefix("conditions").lstrip(".")) from None
    return value


@of_type("compare")
def _compare(value, field, at):
    if not isinstance(value, dict) or len(value) != 1 or (word := next(iter(value))) not in ("all", "any"):
        raise Bad("bad_condition")
    rows = value[word]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise Bad("bad_condition")
    if not rows:
        raise Bad("required")
    if len(rows) > 50:
        raise Bad("too_many")
    for i, row in enumerate(rows):
        if row.get("op") not in OPERATORS:
            raise Bad("bad_value", f"{word}.{i}.op")
        if not at.final and row.get("left") in (None, ""):
            raise Bad("required", f"{word}.{i}.left")
        if not at.final and row["op"] not in WITHOUT_RIGHT and row.get("right") in (None, "", []):
            raise Bad("required", f"{word}.{i}.right")
    return value


@of_type("rows")
def _rows(value, field, at):
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise Bad("bad_value")
    if len(value) > (field.most or 50):
        raise Bad("too_many")
    found = []
    for i, row in enumerate(value):
        made = {}
        for each in field.item_fields:
            try:
                made[each.key] = _one(row.get(each.key, each.default), each, at)
            except Bad as bad:
                raise Bad(bad.code, _dotted(f"{i}.{each.key}", bad.path)) from None
        found.append(made)
    return found


@of_type("inputs")
def _inputs(value, field, at):
    """`[{"key", "label", "type", "required"}]`: what a person fills in before they start the flow."""
    rows = _keyed(value, 20)
    for i, row in enumerate(rows):
        label = row.get("label", "")
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise Bad("required" if label in ("", None) else "bad_text", f"{i}.label")
        if row.get("type", "text") not in INPUTS or not isinstance(row.get("required", False), bool):
            raise Bad("bad_value", f"{i}.type")
    return rows


@of_type("cases")
def _cases(value, field, at):
    """`[{"key", "is"}]`. The key names the way out."""
    rows = _keyed(value, 20, taken=("else", "next", "error", "each", "done"))
    for i, row in enumerate(rows):
        if not at.final and row.get("is") in (None, ""):
            raise Bad("required", f"{i}.is")
    return rows


@of_type("codes")
def _codes(value, field, at):
    """`[{"key", "is"}]` as `cases`, for the status of an answer: "404", "4**" or "404, 410"."""
    rows = _keyed(value, 20, taken=("next", "error"))
    for i, row in enumerate(rows):
        if row.get("is") in (None, ""):
            raise Bad("required", f"{i}.is")
        if not isinstance(row["is"], str) or not all(map(_CODES.fullmatch, codes_in(row["is"]))):
            raise Bad("bad_status_code", f"{i}.is")
    return rows


def codes_in(text):
    """The patterns of one branch, each with three characters. `*` and `x` stand for any digit."""
    return [part.strip().lower().replace("x", "*") for part in text.replace("،", ",").split(",")]


def _keyed(value, most, taken=()):
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise Bad("bad_value")
    if len(value) > most:
        raise Bad("too_many")
    seen = set(taken)
    for i, row in enumerate(value):
        key = row.get("key")
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise Bad("bad_key", f"{i}.key")
        if key in seen:
            raise Bad("twice", f"{i}.key")
        seen.add(key)
    return value


@of_type("duration")
def _duration(value, field, at):
    """`{"amount": 3, "unit": "minutes" | "hours" | "days"}`"""
    if not isinstance(value, dict) or value.get("unit") not in tuple(UNITS):
        raise Bad("bad_value")
    amount = value.get("amount")
    if at.later(field, amount):
        return value
    amount = values.number(amount)
    if amount is None:
        raise Bad("not_a_number", "amount")
    if not 60 <= float(amount) * UNITS[value["unit"]] <= LONGEST_WAIT:
        raise Bad("wait_too_long" if amount > 0 else "out_of_range", "amount")
    return {"amount": values.plain(amount), "unit": value["unit"]}


@of_type("date")
def _date(value, field, at):
    """A day, or a day with a time. Without a time zone it is the organization's."""
    found = values.moment(value)
    if found is None:
        raise Bad("bad_date")
    return found.isoformat()


@of_type("time")
def _time(value, field, at):
    if not isinstance(value, str) or not TIME.fullmatch(value):
        raise Bad("bad_time")
    return value


@of_type("item")
def _item(value, field, at):
    """An ID, a number such as WEB-12, or what an earlier step gave. Whether it exists is asked when the step runs."""
    if isinstance(value, dict):
        value = value.get("id")
    if not isinstance(value, str) or not (scope.uuid_of(value) or CODE.fullmatch(value.strip())):
        raise Bad("no_item" if at.final else "unavailable")
    return value.strip()


@of_type("connection")
def _connection(value, field, at):
    """The ID of a connection. It must be one that whoever the flow runs as may use."""
    if value != str(connections.ready(at.user_id, value, field.source).id):
        raise Bad("no_connection")
    return value


@of_type("url")
def _url(value, field, at):
    if not isinstance(value, str) or len(value) > 4000:
        raise Bad("bad_address")
    return outside.address_of(value)[0]


@of_type("file")
def _file(value, field, at):
    """The address of a spreadsheet, as the browser shows it. A step gets the ID out of one of Google."""
    if not isinstance(value, str) or len(value) > 2000:
        raise Bad("bad_file")
    if field.source == oauth.GOOGLE:
        if not (found := _GOOGLE_FILE.search(value.strip())):
            raise Bad("bad_file")
        return found[1] or found[2]
    if not value.strip().startswith("https://"):
        raise Bad("bad_file")
    return value.strip()


@of_type("json")
def _json(value, field, at):
    """Any data. A draft holds it as the person typed it."""
    if not at.final:
        read(field, value)
    return value


@of_type("code")
def _code(value, field, at):
    if not isinstance(value, str) or len(value) > field.most:
        raise Bad("text_too_long" if isinstance(value, str) else "bad_text")
    return value


def same_day(value):
    """The day of a checked `date`."""
    found = values.moment(value)
    return found.date() if isinstance(found, datetime) else found


def clock(value):
    return time.fromisoformat(value)
