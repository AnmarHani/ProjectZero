# SPDX-License-Identifier: AGPL-3.0-only

"""The reference says all of it, says it in both languages, and is the one that the code makes now."""

import json
import re
from pathlib import Path

import drf_spectacular.validation
import jsonschema
import pytest

from projectzero.api.management.commands.pz_api_reference import made
from projectzero.auto import registry
from projectzero.auto.flow import graph
from projectzero.api.reference import (
    answers,
    by_hand,
    find,
    learned,
    names,
    notes,
    openapi,
    operations,
    promise,
    shapes,
)
from projectzero.core.i18n import LOCALES, catalogue
from projectzero.forms import definition, sharing
from projectzero.ins import spec
from projectzero.ins.views_dashboards import CardBody
from projectzero.org.tokens.v1 import ROWS
from projectzero.req import types
from projectzero.req.views.types import Draft

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]

WRITE = "Write it anew with `manage.py pz_api_reference` and commit what it changes"
KEYS = {names.key_of(row) for row in ROWS.values()}
_ADDRESS = re.compile(r"`(GET|POST|PUT|PATCH|DELETE) /([^`? ]*)")


@pytest.mark.parametrize("locale", LOCALES)
def test_every_address_has_one_sentence(locale):
    texts = {key: text for key, text in catalogue(locale, "api").items() if key.partition(" ")[2]}
    assert sorted(KEYS - texts.keys()) == [], f"Say in locale/{locale}/api.json what these do"
    assert sorted(texts.keys() - KEYS) == [], f"Gone: remove these from locale/{locale}/api.json"
    assert [key for key, text in texts.items() if not text.endswith(".")] == []


def test_every_address_was_seen():
    """`--learn` writes down what an address answers while a test calls it (see `tests/learn.py`)."""
    seen = learned.everything()
    assert sorted(KEYS - seen.keys()) == [], "Call these in a test and run it with `--learn`"
    assert sorted(seen.keys() - KEYS) == [], "Gone: remove these from learned.json"


def test_nothing_written_by_hand_is_left_over():
    given = json.loads((notes.FOLDER / "parameters.json").read_text(encoding="utf-8"))
    by_address = {key for key in given if " " in key}
    written = {*by_hand.BODIES, *by_hand.FORMS, *by_hand.ADDED, *by_hand.UNTOLD, *by_hand.UNSAID}
    written |= {*by_hand.EXAMPLES, *by_hand.ONCE, *by_hand.BODY_IGNORED, *answers.HERE}
    written |= {*notes.by_address(), *by_address}
    assert sorted(written - KEYS) == []


def test_every_body_is_described():
    """By the serializer that checks it, or else in `by_hand.BODIES`."""
    described = {f"{one['method']} {one['path'].removeprefix('/api/v1/')}" for one in operations() if one["body"]}
    sent = {key for key, seen in learned.everything().items() if seen["body"]}
    assert sorted(sent - described) == sorted(by_hand.BODY_IGNORED)


def test_rows_of_different_lists_do_not_mix():
    fields = {f"{one['method']} {one['path'].removeprefix('/api/v1/')}": one["fields"] for one in operations()}
    assert {"name", "state_id"} <= set(fields["GET work-items"]) and "sentence" not in fields["GET work-items"]
    assert "sentence" in fields["GET audit"] and "state_id" not in fields["GET audit"]


def test_nothing_is_promised_that_was_seen_missing():
    """What an answer takes over from others only adds to it."""

    def broken(seen, said, at):
        if set(shapes.types(seen)) - set(shapes.types(said)) and said:
            yield f"{at}: {shapes.types(seen)}"
        if "properties" in seen and "properties" in said:
            yield from (f"{at}.{name}" for name in set(said["required"]) - set(seen["required"]))
            for name, one in seen["properties"].items():
                yield from broken(one, said["properties"].get(name, {}), f"{at}.{name}")
        for key in ("items", "additionalProperties"):
            if seen.get(key) and said.get(key):
                yield from broken(seen[key], said[key], f"{at}[]")

    found = []
    for key, address in learned.everything().items():
        for one in answers.of(key, address)[0]:
            if one["schema"]:
                seen = answers._shown(answers._for_programs(address["answers"][str(one["status"])]["schema"]))[0]
                found += broken(seen, one["schema"], f"{key} ")
    assert found == []


def test_every_parameter_is_described():
    """Or it stands in `by_hand.UNSAID`."""
    missing = {
        f"{operation['method']} {operation['path'].removeprefix('/api/v1/')}: {one['name']}"
        for operation in operations()
        for one in operation["parameters"]
        if one["in"] != "path" and not one["about"]
    }
    for key, seen in learned.everything().items():
        said = {one["name"] for one in by_hand.query(key, seen)}
        missing |= {f"{key}: {name}" for name in {*seen["asked"]} - said - by_hand.unsaid(key)}
    assert sorted(missing) == [], "Describe these in api/reference/guide/parameters.json"


def test_an_example_fits_its_address():
    for operation in operations():
        if operation["example"]:
            jsonschema.validate(operation["example"], operation["body"])
            assert list(_unread(operation["example"], operation["body"])) == [], operation["id"]


def _unread(value, schema):
    """The names in a body that the address does not take, and would ignore without a word."""
    if isinstance(value, list):
        for one in value:
            yield from _unread(one, schema.get("items") or {})
    elif isinstance(value, dict) and "properties" in schema:
        yield from value.keys() - schema["properties"].keys()
        for name in value.keys() & schema["properties"].keys():
            yield from _unread(value[name], schema["properties"][name] or {})


@pytest.mark.parametrize("locale", LOCALES)
def test_the_examples_in_the_guide_work(locale):
    seen = set()
    for block in re.findall(r"```\n(\{.*?)\n```", notes.guide(locale), re.S):
        if "[...]" in block:
            continue
        example = json.loads(block)
        if "graph" in example:
            graph.clean(example["graph"])
        elif "spec" in example:
            CardBody(data=example).is_valid(raise_exception=True)
            spec.check(example["kind"], example["spec"])
        elif "revision" in example:
            draft = definition.clean(example["draft"])
            assert definition.problems(draft, sharing.START) == []
        elif "draft" in example:
            Draft(data=example["draft"]).is_valid(raise_exception=True)
            assert types._problems(example["draft"]) == []
        else:
            continue
        seen |= example.keys()
    assert seen >= {"graph", "spec", "revision"}


@pytest.mark.parametrize("locale", LOCALES)
def test_the_guide_has_every_part_of_a_short_automation(locale):
    parts = [registry._catalogue(place) for place in ({registry.PROJECT: None}, {registry.DEPARTMENT: None})]
    kinds = {kind for both in parts for some in both for kind in some}
    assert {kind for kind in kinds if f"`{kind}`" not in notes.guide(locale)} == set()


@pytest.mark.parametrize("locale", LOCALES)
def test_the_guide_names_addresses_that_exist(locale):
    known = {(row.method, names.parts(row.public)[0]) for row in ROWS.values()}
    shapes_of = {(method, re.sub(r"\{\w+\}", "{}", path)) for method, path in known}
    named = {(method, re.sub(r"\{\w+\}", "{}", path)) for method, path in _ADDRESS.findall(notes.guide(locale))}
    assert named - shapes_of == {("GET", "work-items/WEB-12")}


def test_it_is_openapi():
    schema = Path(drf_spectacular.validation.__file__).with_name("openapi_3_1_schema.json")
    document = json.loads(openapi.text())
    jsonschema.validate(document, json.loads(schema.read_text(encoding="utf-8")))
    schemas = [
        content["schema"]
        for path in document["paths"].values()
        for one in path.values()
        for part in (one.get("requestBody", {}), *one["responses"].values())
        for content in part.get("content", {}).values()
        if "schema" in content
    ]
    for each in schemas:
        jsonschema.Draft202012Validator.check_schema(each)
    ids = [one["operationId"] for path in document["paths"].values() for one in path.values()]
    assert len(ids) == len(set(ids)) == len(ROWS)


def test_the_files_are_fresh():
    old = [path.name for path, text in made().items() if path.read_text(encoding="utf-8") != text]
    assert old == [], WRITE


def test_what_was_published_stays():
    broken = list(promise.broken(promise.published(), promise.now()))
    assert broken == [], "Programs that people have built count on these"


def test_what_counts_as_broken():
    was = {"GET a": {"areas": ["work"], "limited": True, "takes": ["x"], "needs": [], "gives": ["id", "name"]}}
    more = {"areas": ["work"], "limited": True, "takes": ["x", "y"], "needs": [], "gives": ["id", "name", "new"]}
    assert list(promise.broken(was, {"GET a": more, "GET b": more})) == []
    less = {"areas": ["docs", "work"], "limited": False, "takes": [], "needs": ["y"], "gives": ["id"]}
    assert list(promise.broken(was, {"GET a": less})) == [
        "GET a: no longer takes x",
        "GET a: no longer answers with name",
        "GET a: also needs docs",
        "GET a: also needs y",
        "GET a: closed to limited tokens",
    ]
    assert list(promise.broken(was, {})) == ["GET a: gone"]


@pytest.mark.parametrize(
    ("words", "key"),
    [
        ("create a task", "POST projects/{project_id}/work-items"),
        ("comment on a work item", "POST projects/{project_id}/work-items/{work_item_id}/comments"),
        ("log time on a task", "POST work-items/{work_item_id}/time"),
        ("submit a request", "POST requests/{request_id}/submit"),
        ("إنشاء عنصر عمل", "POST projects/{project_id}/work-items"),
    ],
)
def test_some_words_find_the_address(words, key):
    found = [f"{one['method']} {one['path'].removeprefix('/api/v1/')}" for one in find(words, 5)]
    assert key in found


def test_an_answer_can_have_several_types():
    def seen(kind, **schema):
        return {"answers": {"200": {"type": kind, **schema}}, "asked": [], "body": None, "checked": []}

    both = learned.joined(seen("text/csv"), seen("application/json", schema={"type": "object"}))
    both = learned.joined(both, seen("text/csv"))
    assert [(one["type"], one["schema"]) for one in answers.of("GET x", both)[0]] == [
        ("application/json", {"type": "object"}),
        ("text/csv", None),
    ]


def test_shapes():
    one = shapes.of({"id": "11111111-1111-4111-8111-111111111111", "count": 1, "tags": ["a"], "by": None})
    two = shapes.of({"id": "11111111-1111-4111-8111-111111111112", "count": 1.5, "tags": [], "by": "Sara"})
    both = shapes.merge(one, two)
    assert both["properties"] == {
        "id": {"type": "string", "format": "uuid"},
        "count": {"type": "number"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "by": {"type": ["null", "string"]},
    }
    # Always in the same order, or the files would never be fresh.
    more = shapes.of({name: 1 for name in "zyxwvu"})
    assert "".join(shapes.merge(shapes.of({"x": 1, "a": 1}), more)["properties"]) == "xazywvu"
    assert list(shapes.unknown(both, {"id": "x", "count": 2, "tags": [3], "more": 1})) == [
        ".by: not there",
        ".tags[]: integer",
        ".more: not described",
    ]
