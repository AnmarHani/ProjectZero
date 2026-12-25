# SPDX-License-Identifier: AGPL-3.0-only

"""The reference as one text, short enough for an AI agent to read as a whole. Bodies and answers stand in it the way
TypeScript writes types."""

import json
from itertools import groupby

from projectzero.api.reference import notes, operations, shared
from projectzero.api.reference.shapes import types
from projectzero.core.i18n import t
from projectzero.org.tokens.areas import AREAS, shown
from projectzero.org.tokens.v1 import PREFIX

_FORMATS = {"uuid": "uuid", "date": "date", "date-time": "datetime", "time": "time", "email": "email", "uri": "url"}
_KINDS = {"boolean": "boolean", "integer": "int", "number": "number", "null": "null"}


def terse(schema, named=None):
    """`{id: uuid, name: string, parent?: uuid|null, labels: uuid[]}`"""
    if not schema:
        return "any"
    name = (named or {}).get(shared.mark_of(schema))
    if name:
        return name + ("|null" if "null" in types(schema) else "")
    if "enum" in schema:
        return "|".join(json.dumps(value, ensure_ascii=False) for value in schema["enum"])
    return "|".join(_one(kind, schema, named) for kind in sorted(types(schema), key=lambda kind: kind == "null"))


def _one(kind, schema, named):
    if kind == "array":
        inner = terse(schema.get("items"), named)
        return f"({inner})[]" if "|" in inner and not inner.startswith("{") else f"{inner}[]"
    if kind == "object":
        if "properties" in schema:
            return f"{{{_fields(schema, named)}}}"
        inner = schema.get("additionalProperties")
        return f"{{[key]: {terse(inner, named)}}}" if inner else "object"
    if kind == "string":
        return _FORMATS.get(schema.get("format"), "string")
    return _KINDS[kind]


def _fields(schema, named):
    required = schema.get("required", ())
    return ", ".join(
        f"{name}{'' if name in required else '?'}: {terse(field, named)}"
        for name, field in schema["properties"].items()
    )


def text(locale):
    names, schemas = shared.forms()
    known = {row["area"]: row for row in shown(locale)}
    out = [f"# {t('api.word.title', locale)}", "", notes.guide(locale), ""]
    out += [f"## {t('api.word.areas', locale)}", ""]
    out += [f"- `{area}` ({known[area]['name']}): {known[area]['about']}" for area in AREAS]
    out += ["", f"## {t('api.word.forms', locale)}", "", t("api.word.about_forms", locale), "", "```ts"]
    for name, schema in schemas.items():
        out.append(f"{name} = {{{_fields(schema, names)}}}")
    out += ["```", "", f"## {t('api.word.addresses', locale)}", "", t("api.word.about_addresses", locale)]
    ordered = sorted(operations(), key=lambda one: AREAS.index(one["areas"][0]) if one["areas"] else -1)
    for area, some in groupby(ordered, key=lambda one: one["areas"][0] if one["areas"] else None):
        out += ["", f"### {known[area]['name'] if area else t('api.word.every_token', locale)}"]
        for operation in some:
            out += ["", *_lines(operation, names, locale)]
    return "\n".join(out) + "\n"


def _lines(operation, names, locale):
    path = operation["path"].removeprefix(f"/{PREFIX.rstrip('/')}")
    yield f"`{operation['method']} {path}` {operation['summary'][locale]}"
    needs = " + ".join(f"{area}:{operation['level']}" for area in operation["areas"]) or "-"
    yield f"- {t('api.word.needs', locale)}: {needs}" + (
        f"; {t('api.word.limited', locale)}" if operation["limited"] else ""
    )
    if operation["notes"]:
        yield f"- {operation['notes'][locale]}"
    query = [one for one in operation["parameters"] if one["in"] == "query"]
    asked = [f"{one['name']}{'' if one['required'] else '?'}: {terse(one['schema'])}" for one in query]
    if operation["paged"]:
        asked += ["limit?", "cursor?"]
    if asked:
        yield f"- {t('api.word.query', locale)}: `{', '.join(asked)}`"
        yield from (f"  - `{one['name']}`: {one['about'][locale]}" for one in query if one["about"])
    if sent := [one for one in operation["parameters"] if one["in"] == "header"]:
        yield from (f"- {t('api.word.header', locale)}: `{one['name']}`. {one['about'][locale]}" for one in sent)
    if body := operation["body"]:
        kind = "" if operation["body_type"] == "application/json" else f"{operation['body_type']} "
        yield f"- {t('api.word.body', locale)}: {kind}`{terse(body, names)}`"
        if operation["example"]:
            example = json.dumps(operation["example"], ensure_ascii=False)
            yield f"- {t('api.word.example', locale)}: `{example}`"
    answers = " / ".join(_answer(answer, operation, names) for answer in operation["answers"])
    yield f"- {t('api.word.answer', locale)}: {answers}"


def _answer(answer, operation, names):
    if not answer["schema"]:
        return f"{answer['status']} {answer['type'] or ''}".strip()
    schema = answer["schema"]
    if operation["listed"]:
        rows = schema["properties"]["results"]["items"]
        rest = {name: one for name, one in schema["properties"].items() if name not in ("results", *_ENVELOPE)}
        more = f" & {terse({**schema, 'properties': rest}, names)}" if rest else ""
        return f"{answer['status']} `Page<{terse(rows, names)}>{more}`"
    return f"{answer['status']} `{terse(schema, names)}`"


_ENVELOPE = ("next_cursor", "total_count")
