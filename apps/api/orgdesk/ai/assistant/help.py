# SPDX-License-Identifier: AGPL-3.0-only

"""Finds the help text that answers a how-to question, by counting shared words. No model is asked.

A text is `help/<language>/<key>.md`: a title, search words, the steps, and if wanted the page where it is done and the
permission that this page needs. `{workspace}` and `{person}` in a page are filled in for whoever asks.
"""

import re
from functools import cache
from pathlib import Path
from typing import NamedTuple

from orgdesk.ai import prompts
from orgdesk.ai.assistant import meta
from orgdesk.org import workspace

FOLDER = Path(__file__).parent / "help"

# What a shared word counts, by where it stands in the help text.
IN_TITLE, IN_WORDS, IN_BODY = 3, 2, 1
# A text fits when the words of the question count this much on average, or this much together in a longer question.
EACH, TOGETHER = 1.5, 6
MORE = 3

MARKS = re.compile(r"[\u0610-\u061a\u0640\u064b-\u065f\u0670]")
SAME_LETTER = str.maketrans("أإآٱىة", "اااايه")
ARTICLE = re.compile(r"^(?:[وفبك]?ال|لل)(?=\w{2})")
WORD = re.compile(r"\w+")
BUTTON = re.compile(r"\*\*(.+?)\*\*")
QUOTED = {"en": r'"\1"', "ar": r"«\1»"}


class Text(NamedTuple):
    key: str
    title: str
    words: str
    body: str
    page: str | None
    permission: str | None


def same_spelling(text):
    """The text in the one form in which to compare words: small letters, no Arabic marks, one alef, single spaces."""
    return " ".join(MARKS.sub("", text.lower()).translate(SAME_LETTER).split())


def find(text, language, user):
    """The help text for a question, in `language`, and up to three others that fit, as keys and titles.

    The question may be in another language than the person's screens. Its page is left out for who cannot open it.
    """
    keys = search(text)
    if not keys:
        return None, []
    best, *others = (_texts(language)[key] for key in keys[: MORE + 1])
    page = best.page
    if page and best.permission and not meta.holds_anywhere(user.id, best.permission):
        page = None
    page = page and page.format(workspace=workspace.the_workspace().slug, person=user.id)
    return best._replace(page=page), [{"key": other.key, "title": other.title} for other in others]


def search(text):
    """The keys of the texts that fit the first line of a sentence, the best one first."""
    language = prompts.language_of(text)
    asked = _words(text.strip().partition("\n")[0], language)
    found = []
    for key, (title, words, body) in _indexed(language).items():
        worth = [IN_TITLE if w in title else IN_WORDS if w in words else IN_BODY if w in body else 0 for w in asked]
        total = sum(worth)
        if max(worth, default=0) > IN_BODY and (total >= EACH * len(asked) or total >= TOGETHER):
            found.append((-total, len(title - asked), key))
    return [key for *_, key in sorted(found)]


@cache
def _texts(language):
    return {path.stem: _read(path, language) for path in sorted((FOLDER / language).glob("*.md"))}


def _read(path, language):
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    facts = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return Text(
        key=path.stem,
        title=facts["title"],
        words=facts["words"],
        # The panel shows plain text, so the names of buttons get quotation marks.
        body=BUTTON.sub(QUOTED[language], body.strip()),
        page=facts.get("page"),
        permission=facts.get("permission"),
    )


@cache
def _indexed(language):
    return {
        key: tuple(_words(part, language) for part in (text.title, text.words, text.body))
        for key, text in _texts(language).items()
    }


def _words(text, language):
    """The words that say what a text is about, each in one form."""
    return {_one_form(word) for word in WORD.findall(MARKS.sub("", text.lower()))} - _empty_words(language)


def _one_form(word):
    word = ARTICLE.sub("", word.translate(SAME_LETTER))
    if word.isascii():
        # "stickies" and "tasks", but not "access".
        return re.sub(r"(?<=[^s])s$", "", re.sub(r"ies$", "y", word)) if len(word) > 3 else word
    # «طلبًا» is «طلب» at the end of a sentence.
    return word.removesuffix("ا") if len(word) > 3 else word


EMPTY_WORDS = {
    "en": """
        a about an and any are as at be by can could do does for from get have how i if in into is it just me mean my
        of on one or please some that the their them there these they this to want way we what when where which who why
        will with work works would you your
    """,
    "ar": """
        كيف أين ما ماذا ماهو من متى لماذا هل هو هي هذا هذه ذلك تلك في على إلى عن مع أو ثم أن إن لي لنا أنا نحن يمكن
        يمكنني يمكنك أستطيع أريد طريقة يعني معنى كل أي بعض قد لا لم لن إذا عند حتى بعد قبل ليس يتم تم من فضلك
    """,
}


@cache
def _empty_words(language):
    return {_one_form(MARKS.sub("", word)) for word in EMPTY_WORDS[language].split()}
