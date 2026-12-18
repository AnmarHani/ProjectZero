# SPDX-License-Identifier: AGPL-3.0-only

"""The example templates that come with OrgDesk (FR-24.65): each edition may be published as it is, holds what the
design's table of examples says, and is written in its one language."""

import pytest

from orgdesk.proj.tpl import examples, payload

# What design 11.14 says each example holds: variables, work items, and for a project its modules, labels and views.
HOLDS = {
    "onboarding": {"variables": 7, "items": 12, "top": 1},
    "monthly_closing": {"variables": 3, "items": 9, "top": 1},
    "software_release": {"variables": 3, "items": 10, "cycles": 1},
    "client_project": {"variables": 5, "items": 24, "modules": 3, "labels": 6, "views": 2},
    "event": {"variables": 5, "items": 30, "modules": 4},
}
EDITIONS = list(examples.editions())


def test_there_are_five_examples_in_two_languages():
    assert sorted(key for key, *_ in EDITIONS) == sorted(examples.KEYS)
    assert len(EDITIONS) == 10
    assert set(examples.NAMES) == set(HOLDS)


@pytest.mark.parametrize(("key", "kind", "name", "description", "content"), EDITIONS, ids=[one[0] for one in EDITIONS])
def test_each_edition_may_be_published_as_it_is(key, kind, name, description, content):
    problems = payload.validate(content, kind)
    assert [(problem.at, problem.code, problem.params) for problem in problems] == []
    assert name.strip() and description.strip()


@pytest.mark.parametrize("name", examples.NAMES)
def test_each_example_holds_what_the_design_says(name):
    wanted = HOLDS[name]
    for language in examples.LANGUAGES:
        content = examples.edition(examples.source(name)["payload"], language)
        counted = payload.counts(content)
        assert counted["variables"] == wanted["variables"]
        assert counted["items"] == wanted["items"]
        assert counted["cycles"] == wanted.get("cycles", 0)
        assert counted["modules"] == wanted.get("modules", 0)
        if "top" in wanted:
            assert sum(item["parent"] is None for item in content["items"]) == wanted["top"]
        if content["project"]:
            assert len(content["project"]["labels"]) == wanted.get("labels", 0)
            assert len(content["project"]["views"]) == wanted.get("views", 0)


def _texts(value, path=""):
    """Every text outside the variables, with where it is."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for index, one in enumerate(value):
            yield from _texts(one, f"{path}.{index}")
    elif isinstance(value, dict):
        for key, one in value.items():
            if key != "variables":
                yield from _texts(one, f"{path}.{key}")


ARABIC = set(range(0x0600, 0x0700))
# The parts of a payload that are words for people to read. Rules, colors and keys are the same in both editions.
WORDS = ("title", "description_html", "description", "name", "name_ar")


@pytest.mark.parametrize("name", examples.NAMES)
def test_each_edition_is_in_its_own_language(name):
    found = examples.source(name)
    english = examples.edition(found["payload"], "en")
    arabic = examples.edition(found["payload"], "ar")
    assert english["variables"] == arabic["variables"] == found["payload"]["variables"]
    for language, content in (("en", english), ("ar", arabic)):
        for path, text in _texts(content):
            if path.rsplit(".", 1)[-1] not in WORDS:
                continue
            # Only what is left once the variables are taken out says which language a text is in.
            words = "".join(part.split("}}")[-1] for part in text.split("{{"))
            if not any(letter.isalpha() for letter in words):
                continue
            has_arabic = any(ord(letter) in ARABIC for letter in words)
            wanted = path.endswith(".name_ar") or language == "ar"
            assert has_arabic == wanted, (language, path, text)


@pytest.mark.parametrize("name", examples.NAMES)
def test_both_editions_have_the_same_dates_and_shape(name):
    english, arabic = (examples.edition(examples.source(name)["payload"], one) for one in examples.LANGUAGES)
    for left, right in zip(english["items"], arabic["items"], strict=True):
        for part in ("n", "parent", "start", "due", "assignees", "only_when", "cycle", "modules", "priority"):
            assert left.get(part) == right.get(part), (name, left["n"], part)
    assert english["links"] == arabic["links"]


def test_a_label_of_the_english_edition_keeps_its_arabic_name():
    english = examples.edition(examples.source("client_project")["payload"], "en")
    arabic = examples.edition(examples.source("client_project")["payload"], "ar")
    assert english["project"]["labels"][0] == {"name": "Design", "name_ar": "التصميم", "color": "#7C3AED"}
    assert arabic["project"]["labels"][0] == {"name": "التصميم", "color": "#7C3AED"}
    assert english["project"]["states"][1]["name_ar"] == "للتنفيذ"
    # A label of a work item is matched with the project's by its name in the edition's language.
    assert {label["name"] for item in arabic["items"] for label in item.get("labels", [])} <= {
        label["name"] for label in arabic["project"]["labels"]
    }
