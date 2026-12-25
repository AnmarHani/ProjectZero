# SPDX-License-Identifier: AGPL-3.0-only

"""The reference as OpenAPI 3.1. What OpenAPI has no word for stands in fields that begin with `x-`:

x-summary-ar    the sentence in Arabic, also of a tag as `x-name-ar`
x-areas         {area: "read" or "write"}, all of them needed
x-limited       whether a token that is limited to chosen places may use the address
x-notes, x-notes-ar    what one has to know besides, when there is something
"""

import json
from http import HTTPStatus

from projectzero.api.reference import notes, operations, shared
from projectzero.api.reference.shapes import types
from projectzero.core.i18n import t
from projectzero.org.tokens.areas import AREAS, shown
from projectzero.org.tokens.outside import MOST, USUAL
from projectzero.org.tokens.v1 import PREFIX

VERSION = "1"


def document():
    names = {locale: {row["area"]: row for row in shown(locale)} for locale in ("en", "ar")}
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "ProjectZero API",
            "version": VERSION,
            "description": notes.guide("en"),
            "x-description-ar": notes.guide("ar"),
            "license": {"name": "AGPL-3.0-only", "identifier": "AGPL-3.0-only"},
        },
        "servers": [{"url": f"/{PREFIX.rstrip('/')}", "description": "Below the address of your ProjectZero"}],
        "security": [{"token": []}],
        "tags": [
            {
                "name": area,
                "description": f"{names['en'][area]['name']}. {names['en'][area]['about']}",
                "x-name": names["en"][area]["name"],
                "x-name-ar": names["ar"][area]["name"],
                "x-description-ar": names["ar"][area]["about"],
            }
            for area in AREAS
        ],
        "paths": _paths(),
        "components": {
            "securitySchemes": {
                "token": {
                    "type": "http",
                    "scheme": "bearer",
                    "description": t("api.word.token", "en"),
                    "x-description-ar": t("api.word.token", "ar"),
                }
            },
            "parameters": {
                "limit": _paging("limit", {"type": "integer", "minimum": 1, "maximum": MOST, "default": USUAL}),
                "cursor": _paging("cursor", {"type": "string"}),
            },
            "responses": {"Refusal": _refusal()},
            "schemas": {
                "Refusal": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string"},
                        "message": {"type": "string"},
                        "details": {"type": "object"},
                    },
                    "required": ["code", "message", "details"],
                },
                **{name: _inside(schema) for name, schema in shared.forms()[1].items()},
            },
        },
    }


def _named(schema):
    """With a reference where an object has a name."""
    if not schema:
        return {}
    name = shared.forms()[0].get(shared.mark_of(schema))
    if not name:
        return _inside(schema)
    found = {"$ref": f"#/components/schemas/{name}"}
    return {"anyOf": [found, {"type": "null"}]} if "null" in types(schema) else found


def _inside(schema):
    schema = dict(schema)
    for key in ("items", "additionalProperties"):
        if key in schema:
            schema[key] = _named(schema[key])
    if "properties" in schema:
        schema["properties"] = {name: _named(one) for name, one in schema["properties"].items()}
    return schema


def _paging(name, schema):
    return {
        "name": name,
        "in": "query",
        "description": t(f"api.parameter.{name}", "en"),
        "x-description-ar": t(f"api.parameter.{name}", "ar"),
        "schema": schema,
    }


def _refusal():
    return {
        "description": t("api.word.refusal", "en"),
        "x-description-ar": t("api.word.refusal", "ar"),
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Refusal"}}},
    }


def _paths():
    paths = {}
    for operation in operations():
        path = operation["path"].removeprefix(f"/{PREFIX.rstrip('/')}")
        paths.setdefault(path, {})[operation["method"].lower()] = _operation(operation)
    return dict(sorted(paths.items()))


def _operation(operation):
    found = {
        "operationId": operation["id"],
        "summary": operation["summary"]["en"],
        "x-summary-ar": operation["summary"]["ar"],
        "tags": operation["areas"],
        "x-areas": dict.fromkeys(operation["areas"], operation["level"]),
        "x-limited": operation["limited"],
    }
    if operation["notes"]:
        found |= {"description": operation["notes"]["en"], "x-description-ar": operation["notes"]["ar"]}
    parameters = [_parameter(one) for one in operation["parameters"]]
    if operation["paged"]:
        parameters += [{"$ref": f"#/components/parameters/{name}"} for name in ("limit", "cursor")]
    if parameters:
        found["parameters"] = parameters
    if operation["body"]:
        content = {"schema": _named(operation["body"])}
        if operation["example"]:
            content["example"] = operation["example"]
        found["requestBody"] = {
            "required": bool(operation["body"].get("required")),
            "content": {operation["body_type"]: content},
        }
    found["responses"] = {**_responses(operation["answers"]), "default": {"$ref": "#/components/responses/Refusal"}}
    return found


def _parameter(one):
    found = {"name": one["name"], "in": one["in"], "required": one["required"], "schema": one["schema"] or {}}
    if one["about"]:
        found |= {"description": one["about"]["en"], "x-description-ar": one["about"]["ar"]}
    return found


def _responses(answers):
    found = {}
    for answer in answers:
        response = found.setdefault(str(answer["status"]), {"description": HTTPStatus(answer["status"]).phrase})
        if answer["type"]:
            content = {"schema": _named(answer["schema"])} if answer["schema"] else {}
            response.setdefault("content", {})[answer["type"]] = content
    return found


def text():
    return json.dumps(document(), ensure_ascii=False, indent=1) + "\n"
