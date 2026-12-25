# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The one list of steps. What is registered here can be saved, drawn and run, and nothing else.

    @steps.register("task_comment", "tasks", icon="message-square", effect=INSIDE, fields=[ITEM, TEXT])
    def comment(ctx, params):
        ...
        return {"task": data.task(...)}

What it returns is its output, and the run goes on through the port "next".

It may also return `Done`, `Wait`, `Each` or `End`. It raises `registry.Bad` or `PzError` when it cannot do its work.
`ctx` is `context.Context`. `params` hold every field, with its default, and no `{{ }}` any more.

A step with the effect `INSIDE` writes in our database: it is undone together with its row. One with the effect
`OUTSIDE` calls something else: it runs outside a transaction, may be tried again and is never repeated after a crash.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, NamedTuple

from projectzero.auto import registry
from projectzero.core import i18n
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT

GROUPS = ("triggers", "tasks", "requests", "people", "logic", "web", "apps", "ai")
NONE, INSIDE, OUTSIDE = "none", "inside", "outside"
EVERYWHERE = frozenset((PROJECT, DEPARTMENT, ORGANIZATION))
ABOVE_PROJECTS = frozenset((DEPARTMENT, ORGANIZATION))
NEXT, ERROR = "next", "error"


class Done(NamedTuple):
    output: Any
    # None ends the branch.
    port: str | None = NEXT


class Wait(NamedTuple):
    until: datetime
    output: Any = None


class Each(NamedTuple):
    items: list


class End(NamedTuple):
    """The whole run is over."""

    failed: bool
    message: str = ""


class Failed(registry.Bad):
    """What went wrong outside. The text is shown to the author of the flow only. `output` is what the steps after
    "On error" get besides it."""

    def __init__(self, code, text="", output=None):
        super().__init__(code)
        self.text = text
        self.output = output


@dataclass(frozen=True)
class Field:
    """One setting of a step. Its texts are `flows.field.<kind>.<key>` or `flows.field.<key>`, and so on for `help`."""

    key: str
    type: str
    required: bool = False
    default: Any = None
    templated: bool = False
    # A single `{{ }}` keeps its type. Otherwise a text field gives text.
    keep: bool = False
    # The values one may choose, or for a field of an item those that are there besides the custom fields.
    options: tuple = ()
    # `{key: value}` or `{key: [values]}`: it counts only while another setting has this value.
    shown_if: dict | None = None
    # Where the choices come from: a list of `GET automation/options/`, or the kind of a connection.
    source: str | None = None
    item_fields: tuple = ()
    least: int | None = None
    most: int | None = None
    # People who can be given work. Otherwise everybody who may be told.
    assignable: bool = False
    # Addresses are allowed among people.
    emails: bool = False
    places: frozenset = EVERYWHERE


AUTOMATION, OWNER, STARTER = "automation", "owner", "starter"
# For a step that leaves a name behind.
SHOWN_AS = Field("shown_as", "choice", required=True, default=AUTOMATION, options=(AUTOMATION, OWNER, STARTER))


@dataclass
class Kind:
    kind: str
    group: str
    icon: str
    fields: tuple
    # With `ERROR` among them, a failure goes there as soon as a line does.
    ports: tuple
    # The key of a field whose entries are ports too, before those in `ports`.
    ports_from: str | None
    effect: str
    places: frozenset
    run: Callable | None
    # For a step that waits: what it does when its time has come or somebody has answered.
    resume: Callable | None
    # What it would do, for a test without effects.
    preview: Callable | None
    # `check(place, user_id, params)` raises `Bad` for what no single field can tell.
    check: Callable | None
    # An example of its output, or a function that gives it.
    sample: Any
    # `available(user_id, place)` gives the code of the reason why it cannot be used here.
    available: Callable | None
    # For triggers. `matches(params, detail)` is asked when something happened. `load(ctx, detail)` gives the output
    # when the run begins, or None when it is not for the author to see.
    matches: Callable | None = None
    load: Callable | None = None
    # What it begins with in a test: "task", "request", "input", "body" or None.
    about: str | None = None
    # `example(user, params, given)` makes an event for a test out of what the person gave, if they gave anything.
    example: Callable | None = None

    @property
    def is_trigger(self):
        return self.group == "triggers"

    def field(self, key):
        return next((field for field in self.fields if field.key == key), None)

    def fields_at(self, place):
        return [field for field in self.fields if next(iter(place)) in field.places]


KINDS = {}
# Where the choices of a field with a `source` come from, if the screen does not know them already.
_CHOICES = {}


def choices_of(source):
    """`read(user_id, place, locale)` gives `[{"value", "label"}]`. With `sample`, a choice says what the step gives."""

    def bind(read):
        _CHOICES[source] = read
        return read

    return bind


def register(
    kind,
    group,
    *,
    icon,
    fields=(),
    ports=(NEXT,),
    ports_from=None,
    effect=NONE,
    places=EVERYWHERE,
    resume=None,
    preview=None,
    check=None,
    sample=None,
    available=None,
):
    registry.check_name(kind)
    if group not in GROUPS or effect not in (NONE, INSIDE, OUTSIDE) or kind in KINDS:
        raise ValueError(kind)

    def bind(run):
        given = (icon, tuple(fields), tuple(ports), ports_from, effect, frozenset(places), run, resume, preview, check)
        KINDS[kind] = Kind(kind, group, *given, sample or {}, available)
        return run

    return bind


def register_trigger(
    kind, *, icon, fields=(), places=EVERYWHERE, load, matches=None, about=None, check=None, sample=None, example=None
):
    register(kind, "triggers", icon=icon, fields=fields, places=places, check=check, sample=sample)(None)
    made = KINDS[kind]
    made.load, made.matches = load, matches or (lambda params, detail: True)
    made.about, made.example = about, example


def get(kind):
    return KINDS.get(kind) if isinstance(kind, str) else None


def is_shown(field, params):
    """Whether the setting counts, by the values of the others."""
    return all(
        params.get(key) in (wanted if isinstance(wanted, list) else [wanted])
        for key, wanted in (field.shown_if or {}).items()
    )


def params_of(spec, node, place):
    """The settings that count, with the defaults of those that were never touched."""
    given = node["params"]
    params = {field.key: given.get(field.key, field.default) for field in spec.fields_at(place)}
    return {key: value for key, value in params.items() if is_shown(spec.field(key), params)}


def ports_of(spec, node):
    """The names of the ways out of this very step."""
    own = node["params"].get(spec.ports_from) if spec.ports_from else None
    keys = [str(case.get("key")) for case in own if isinstance(case, dict)] if isinstance(own, list) else []
    failed = [ERROR] if node["on_error"] == "path" and not spec.is_trigger and ERROR not in spec.ports else []
    return [*keys, *spec.ports, *failed]


def text(name, locale=None, **params):
    return i18n.t(f"flows.{name}", locale, **params)


def label(kind, locale=None):
    return text(f"step.{kind}", locale) if kind in KINDS else str(kind)


def _first(locale, *names):
    texts = i18n.catalogue(locale, "flows")
    return next((texts[name] for name in names if name in texts), None)


def catalogue(user_id, place, locale):
    """Every step that exists for this place, with all that a screen needs to draw it and to ask for its settings."""
    scope = next(iter(place))
    found = []
    for spec in KINDS.values():
        if scope not in spec.places:
            continue
        why = spec.available(user_id, place) if spec.available else None
        found.append(
            {
                "kind": spec.kind,
                "group": spec.group,
                "label": label(spec.kind, locale),
                "text": text(f"about.{spec.kind}", locale),
                "icon": spec.icon,
                "trigger": spec.is_trigger,
                "about": spec.about,
                "ports": [
                    {"key": port, "label": _first(locale, f"port.{spec.kind}.{port}", f"port.{port}")}
                    for port in spec.ports
                ],
                "ports_from": spec.ports_from,
                "effect": spec.effect,
                "fields": [_with_choices(field, spec.kind, user_id, place, locale) for field in spec.fields_at(place)],
                "sample": spec.sample() if callable(spec.sample) else spec.sample,
                "available": why is None,
                "why": why and {"code": why, "message": text(f"problem.{why}", locale)},
            }
        )
    groups = [group for group in GROUPS if any(step["group"] == group for step in found)]
    return {"groups": [{"key": group, "label": text(f"group.{group}", locale)} for group in groups], "steps": found}


def _with_choices(field, kind, user_id, place, locale):
    told = describe(field, kind, locale)
    if field.source in _CHOICES:
        told["options"] = _CHOICES[field.source](user_id, place, locale)
    return told


def describe(field, kind, locale):
    def option(value):
        return _first(locale, f"option.{kind}.{field.key}.{value}", f"option.{field.key}.{value}", f"option.{value}")

    return {
        "key": field.key,
        "label": _first(locale, f"field.{kind}.{field.key}", f"field.{field.key}"),
        "help": _first(locale, f"help.{kind}.{field.key}", f"help.{field.key}"),
        "type": field.type,
        "required": field.required,
        "default": field.default,
        "options": [{"value": value, "label": option(value)} for value in field.options],
        "templated": field.templated,
        "shown_if": field.shown_if,
        "source": field.source,
        "item_fields": [describe(each, kind, locale) for each in field.item_fields],
        "min": field.least,
        "max": field.most,
        "assignable": field.assignable,
        "emails": field.emails,
    }
