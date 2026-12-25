# SPDX-License-Identifier: AGPL-3.0-only

"""One form in which to compare words, whoever typed them."""

import re

MARKS = re.compile(r"[\u0610-\u061a\u0640\u064b-\u065f\u0670]")
SAME_LETTER = str.maketrans("أإآٱىة", "اااايه")
# Arabic and Persian keyboards write their own.
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# «للتصميم» is «ل» and «التصميم».
FOR_THE = re.compile(r"(?<!\w)([وف]?)لل")


def same_spelling(text):
    """The text in the one form in which to compare words: small letters, no Arabic marks, one alef, single spaces."""
    return " ".join(MARKS.sub("", text.lower()).translate(SAME_LETTER).split())


def stands_in(words, text):
    """Whether the text has these very words. Arabic joins "and", "to" and "for" to the word that follows."""
    words, text = same_spelling(words), FOR_THE.sub(r"\1ل ال", same_spelling(text))
    return bool(words and re.search(rf"(?<!\w)[وفبلك]{{0,2}}{re.escape(words)}(?!\w)", text))
