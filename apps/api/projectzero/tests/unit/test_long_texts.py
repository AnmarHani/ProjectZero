# SPDX-License-Identifier: AGPL-3.0-only

"""A long text of one person holds the server up for nobody else."""

import re
import time
from collections import Counter
from itertools import count
from types import SimpleNamespace

import pytest

from projectzero.ai import clean, fill
from projectzero.ai.assistant import refs, router
from projectzero.core import svg_check
from projectzero.forms import described
from projectzero.items.imports import plan
from projectzero.proj.tpl import answers, capture, payload

pytestmark = [pytest.mark.unit]

LONG = 200_000
SPACES = " " * LONG
LINE = fill.Line(1, "Name", "title", "ar", 2 * LONG)


def cleaned(text):
    cleaner = clean.Cleaner("https://ours.test")
    return cleaner.feed(text) + cleaner.rest()


def problems(text):
    content = {"format": 1, "kind": "work_item", "items": [{"n": 1, "title": "Hire", "description_html": text}]}
    return [(each.at, each.code) for each in payload.validate(content, "work_item") if "description" in each.at]


def without_pictures(text):
    return capture._Writer._description(SimpleNamespace(left_out=Counter()), text)


@pytest.mark.parametrize(
    "read, text, expected",
    [
        (problems, "{{" + SPACES, [("items.0.description_html", "too_long")]),
        (lambda text: re.findall(payload.IN_TEXT, text), "{{" + SPACES, []),
        (lambda text: answers.filled(text, str), "{{" + SPACES, "{{" + SPACES),
        (clean.from_html, f"<p>a{SPACES}b</p>", f"a{SPACES}b"),
        (cleaned, f"a{SPACES}b", f"a{SPACES}b"),
        (cleaned, f"[a]({SPACES}b", f"[a]({SPACES}b"),
        (cleaned, "[a](" * (LONG // 4), "[a](" * (LONG // 4)),
        (cleaned, "[a](b)" * (LONG // 6) + " c", "a" * (LONG // 6) + " c"),
        (cleaned, "![" * (LONG // 2) + " c", "![" * (LONG // 2) + " c"),
        (cleaned, "<a" * (LONG // 2), "< a" * (LONG // 2)),
        (cleaned, "a" * LONG + " b", "a" * LONG + " b"),
        (lambda text: fill.check(text, LINE), f"a{SPACES}b", f"a{SPACES}b"),
        (lambda text: fill.check(text, LINE), f"<{SPACES}1", f"<{SPACES}1"),
        (fill._one_line, f"a{SPACES}b", f"a{SPACES}b"),
        (described._plain, f"a{SPACES}b", "a b"),
        (plan._ADDRESS.findall, "a" * LONG, []),
        (
            without_pictures,
            "<p>a</p>" + "<image-component " * (LONG // 17),
            "<p>a</p>" + "<image-component " * (LONG // 17),
        ),
        (router.never, "move items" + " to" * (LONG // 3), None),
        (router.never, "move 1" + "-1" * (LONG // 2), None),
        (refs.QUOTE.search, "«" * LONG, None),
        (refs.QUOTE.search, "«a" * (LONG // 2), None),
        (lambda text: svg_check._is_harmless("d", text), "a" * LONG, True),
    ],
    ids=count(),  # not the texts
)
def test_it_is_read_in_less_than_a_second(read, text, expected):
    start = time.process_time()
    found = read(text)
    assert time.process_time() - start < 1
    assert found == expected


def test_what_lies_inside_many_others_is_taken_out_too():
    for text in ("<" * 500 + "b>" * 500, "[a](" * 500 + "https://x.test" + ")" * 500):
        assert not re.search(r"<b|\]\(|https:", cleaned(text))


def test_the_same_answers_as_before():
    assert [fill._one_line(text) for text in (" a \n\n b\nc ", "a", "")] == ["a ¶ b ¶ c", "a", ""]
    assert fill.check("a \t¶ b", LINE) == "a\nb"
    assert [described._plain(text) for text in ("a \u2014 b\u2014c", "2\u20133", "a \u2013\n b")] == [
        "a, b, c",
        "2\u20133",
        "a, b",
    ]
    assert router.never("Move WEB-1 to Omar and to the project Website") == "project"
    assert router.never("انقل هذه العناصر إلى مشروع الموقع") == "project"
    assert [refs.QUOTE.search(text)[1] for text in ('the task "Hire"', "المهمة «توظيف»", "“Hire”")] == [
        "Hire",
        "توظيف",
        "Hire",
    ]
    assert plan._ADDRESS.findall("Sara <sara@x.test>, omar@y.test;a@b@c") == ["sara@x.test", "omar@y.test", "a@b@c"]
    assert svg_check.FUNCTION.findall("rotate(1) url-x (") == ["rotate", ""]
