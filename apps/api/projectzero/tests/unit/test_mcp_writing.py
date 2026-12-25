# SPDX-License-Identifier: AGPL-3.0-only

import time

import pytest

from projectzero.mcp.writing import to_html, to_markdown, with_mentions, would_lose

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]

ROUND = [
    "One line",
    "# Heading\n\nText with **bold**, *italic*, ~~gone~~ and `code *as is*`",
    "- one\n- two\n  - inside\n- three",
    "1. first\n2. second",
    "- [ ] open\n- [x] done",
    "> quoted",
    "```\nif a < b:\n    **no mark**\n```",
    "[the plan](https://example.com/a?b=1&c=2)",
    "https://example.com",
    "أول سطر\n\n- بند **مهم**",
    "above\n\n---\n\nbelow",
]


def test_a_whole_name_after_an_at_sign_is_a_person():
    people = {"1": "Lina", "2": "Lina Haddad", "3": "Omar", "4": "Omar", "5": "سارة <س>"}

    def named(text):
        _, ids, nobody = with_mentions(to_html(text), people)
        return ids, nobody

    assert named("@Lina Haddad, then @lina.") == (["2", "1"], [])
    assert named("@Linatest") == ([], ["Linatest"])
    assert named("Two are called so: @Omar, but this is one: @person:4") == (["4"], ["Omar"])
    assert named("شكرًا @سارة <س>") == (["5"], [])
    assert named("[page](https://example.com/@Lina) `@Lina` a@Lina.example") == ([], [])


@pytest.mark.parametrize("text", ROUND)
def test_there_and_back(text):
    assert to_markdown(to_html(text)) == text


def test_what_an_agent_writes_is_text_and_never_html():
    html = to_html("<script>alert(1)</script> <img src=x onerror=y>\n\n# <b>\n\n- <i>\n\n```\n</code><script>\n```")
    assert "<script" not in html and "<img" not in html and "<b>" not in html and "<i>" not in html
    assert to_html("[a](javascript:alert(1))") == "<p>[a](javascript:alert(1))</p>"
    assert 'href="https://example.com/&quot;onclick=' in to_html('[a](https://example.com/"onclick=x)')


def test_marks_inside_words_stay():
    assert to_html("snake_case_name and 2 * 3 * 4") == "<p>snake_case_name and 2 * 3 * 4</p>"


def test_empty():
    assert to_html("") == to_html("\n \n") == "<p></p>"
    assert to_markdown(None) == to_markdown("<p></p>") == ""


def test_what_cannot_be_written_as_markdown_is_noticed():
    assert not would_lose(to_html("\n\n".join(ROUND)))
    assert would_lose("<p>a</p><image-component src='1'></image-component>")
    assert would_lose("<table><tr><td>a</td></tr></table>")
    # Whoever is mentioned gets a notice, and written as a name they would not.
    assert would_lose('<p><mention-component entity_identifier="7"></mention-component></p>')


def test_people_and_pictures():
    html = '<p>Ask <mention-component entity_identifier="7"></mention-component></p><image-component></image-component>'
    assert to_markdown(html, {"7": "Lina"}) == "Ask @Lina\n\n[picture]"
    assert to_markdown(html) == "Ask @somebody\n\n[picture]"
    assert (
        to_markdown("<table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>")
        == "| a | b |\n| 1 | 2 |"
    )


@pytest.mark.parametrize(
    "text", ["*" * 50_000, "_a" * 50_000, "[" * 50_000, "`" * 50_001, "- " * 50_000, "> " * 50_000]
)
def test_a_text_made_to_be_slow_is_not(text):
    started = time.monotonic()
    to_html(text)
    assert time.monotonic() - started < 3


def test_a_deep_text_ends():
    assert "deep" in to_markdown("<blockquote>" * 3_000 + "deep" + "</blockquote>" * 3_000)
