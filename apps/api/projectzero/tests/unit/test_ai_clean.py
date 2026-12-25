# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai.clean import Cleaner, from_html

pytestmark = [pytest.mark.unit, pytest.mark.feature("ai_connections")]

SENT = "The manual is at https://ours.test/manual and www.ours.test."


def clean(pieces):
    cleaner = Cleaner(SENT)
    return "".join([*map(cleaner.feed, pieces), cleaner.rest()])


@pytest.mark.parametrize(
    "answer, shown",
    [
        # Plain text stays as it is, also where it looks like HTML or Markdown.
        (
            "Tom & Jerry: a < b, 3<5, x->y &amp; z\n\n  - [ ] one [1]\t",
            "Tom & Jerry: a < b, 3<5, x->y &amp; z\n\n  - [ ] one [1]\t",
        ),
        ("الطابعة معطلة، والحل بسيط.", "الطابعة معطلة، والحل بسيط."),
        ("Retry if count<max, then stop", "Retry if count< max, then stop"),
        ("Ask Huda <huda@example.com>", "Ask Huda huda@example.com"),
        # HTML
        ("<p>One <b>two</b></p>Three<br/>four", "One two\nThree\nfour"),
        ("a <img alt='x > y' src=\"https://x.test/a.png\"> b", "a  b"),
        ("a <script>if (a > b) steal()</script><!-- a > b --> b", "a  b"),
        ("<textarea><img src=x onerror=steal()></textarea>b", "b"),
        ("<plaintext><b>a</b>", "a"),
        ("<<b>img src=x onerror=steal()>b", "b"),
        ("&lt;img src=x&gt;", "&lt;img src=x&gt;"),
        ('It ends here <img src="https://x.te', "It ends here "),
        # Links and images
        ("See [the manual](https://ours.test/manual).", "See [the manual](https://ours.test/manual)."),
        ("See https://ours.test/manual, www.ours.test.", "See https://ours.test/manual, www.ours.test."),
        ("See <https://ours.test/manual>", "See https://ours.test/manual"),
        ("See [the new manual](https://x.test/a 'b') now", "See the new manual now"),
        ("See [a b](javascript:steal()) and [c](//x.test)", "See a b) and c"),
        ("See https://x.test/a?b=c&d, _WWW.x.test/a_ or نصhttp://x.test.", "See , _ or نص."),
        ("A ![the picture](https://ours.test/manual) B", "A  B"),
        ("https://x.<b></b>test/a [a](https://x.<i>test</i>/b)", " a"),
        ("<[a](b)img src=x> c", " c"),
    ],
)
def test_an_answer_becomes_plain_text_wherever_it_is_cut(answer, shown):
    assert clean([answer]) == shown
    assert clean(answer) == shown, "one character at a time"
    for place in range(len(answer)):
        assert clean([answer[:place], answer[place:]]) == shown


def test_words_are_shown_as_soon_as_they_are_complete():
    cleaner = Cleaner(SENT)
    assert [cleaner.feed(piece) for piece in ("The pri", "nter on ", "floor", " <b>2", "</b> is")] == [
        "The ",
        "printer on ",
        "",
        "floor ",
        "2 ",
    ]
    assert cleaner.rest() == "is"


@pytest.mark.parametrize(
    "kept, text",
    [
        ("<p>One <b>two</b></p><p></p><ul><li><p>three</p></li><li><p>four</p></li></ul>", "One two\nthree\nfour"),
        ('<p>One<br class="hard-break">Two<BR data-id="3" />Three</p>', "One\nTwo\nThree"),
        ("<p>3 &lt; 5 &amp; 7</p>", "3 < 5 & 7"),
        ('<p>Ask <mention-component id="x"></mention-component> today</p><img src="a.png">', "Ask  today"),
        ("<p></p>", ""),
        ("", ""),
    ],
)
def test_the_text_of_a_description(kept, text):
    assert from_html(kept) == text
