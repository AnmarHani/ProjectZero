# SPDX-License-Identifier: AGPL-3.0-only

"""Tells what a sentence is, by fixed rules. Asking the model would double the wait on a slow server, and the panel
offers the other kinds in any case."""

import re

from orgdesk.ai.assistant import help

HELP, FIND, DO, SUMMARY = "help", "find", "do", "summary"
KINDS = (HELP, FIND, DO, SUMMARY)


def _starts_with(*words):
    return re.compile(rf"(?:{'|'.join(words)})(?!\w)".translate(help.SAME_LETTER))


PLEASE = re.compile(r"^(?:please|من فضلك)[\s,،]+")
# These ask how the app works and nothing else.
HOW = _starts_with("how do i", "how to", "how can i", "كيف")
# These may as well ask about a work item, so a help text has to fit too.
MAYBE_HOW = _starts_with(
    *("where do i", "where is", "what is an?", "what does", "can i", "why can[’']?t i"),
    *("أين", "ما ?هو", "ما ?هي", "ماذا يعني", "هل يمكن(?:ني|نا)?"),
)
FIND_WORDS = _starts_with(
    *("what", "which", "who", "show", "list", "find", "how many"),
    *("ما", "ماذا", "من", "أي", "كم", "عرض", "بحث"),
)
QUESTION = re.compile(r"[?؟][\s\"'»”’).]*$")
SUMMARIZE = _starts_with("summari[sz]e", "تلخيص", "لخص")
ITEM_CODE = re.compile(r"(?<![\w-])[^\W\d_]\w{0,11}-\d+(?![\w-])")


def kind(text, mode, where):
    """`help`, `find`, `do` or `summary`. `mode` is what the person chose in the panel, and it wins.

    Only the first line decides. What follows it are pasted notes.
    """
    if mode:
        return mode
    line = help.MARKS.sub("", text.strip().partition("\n")[0].lower()).translate(help.SAME_LETTER)
    line = PLEASE.sub("", line)
    if HOW.match(line) or (MAYBE_HOW.match(line) and help.search(line)):
        return HELP
    if QUESTION.search(line) or FIND_WORDS.match(line):
        return FIND
    named = set(ITEM_CODE.findall(line))
    if SUMMARIZE.match(line) and (len(named) == 1 or (not named and where.get("item"))):
        return SUMMARY
    return DO
