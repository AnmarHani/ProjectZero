# SPDX-License-Identifier: AGPL-3.0-only

"""Tells what a sentence is, by fixed rules. Asking the model would double the wait on a slow server, and the panel
offers the other kinds in any case."""

import re

from projectzero.ai.assistant import approvals, help, intents
from projectzero.ai.spelling import SAME_LETTER, same_spelling

HELP, FIND, DO, SUMMARY = "help", "find", "do", "summary"
KINDS = (HELP, FIND, DO, SUMMARY)


def _starts_with(*words):
    return re.compile(rf"(?:{'|'.join(words)})(?!\w)".translate(SAME_LETTER))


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
ASK_TO_CREATE = _starts_with(
    r"(?:(?:can|could|would) you (?:please )?)?(?:create|make|add|turn|convert|take)",
    r"(?:هل يمكنك )?(?:أنشئ|إنشاء|أضف|إضافة|حول|تحويل)",
)
SUMMARIZE = _starts_with("summari[sz]e", "تلخيص", "لخص")
ITEM_CODE = re.compile(rf"(?<![\w-]){intents.ITEM_CODE}(?![\w-])")


def _asks_for(*wishes, then=None):
    """A sentence that begins with one of the wishes, or goes on with `then`, such as "and delete them". What stands
    anywhere else is not meant: "add a task to delete the old files" wants a task."""
    begin = r"^(?:(?:can|could|would) you |i (?:want|need)(?: you)? to |(?:أريد|أرجو|يرجى|الرجاء) )?"
    later = rf"|(?:(?:\b(?:and|then|also|ثم)|[,،;؛.]) |\bو)(?:{then})" if then else ""
    return re.compile(rf"{begin}(?:{'|'.join(wishes)}){later}".translate(SAME_LETTER))


_THEM = r"(?:it|them|this|these|those|all|every\w*|my|the (?:sticky|stickies|tasks?|requests?|work items?))\b"
# What the assistant never does, whatever the model says. Each has its sentence in `locale/*/ai.json`.
NEVER = {
    "delete": _asks_for(
        *(r"(?:delete|erase)\b", r"(?:احذف|حذف)(?:ها|هم|هما|ه)?\b"),
        then=rf"(?:delete|erase) {_THEM}|(?:احذف|حذف)(?:ها|هم|هما|ه)\b",
    ),
    "approve": _asks_for(
        r"(?:approve|reject)\b",
        *(r"send back (?:(?:the|this|my) )?request\b", r"send (?:(?:the|this|my) )?request (?:\S+ )?back\b"),
        *(r"(?:ال)?موافقة على ", "وافق على ", r"(?:ارفض|رفض)\b", r"(?:أعد|إعادة) الطلب\b"),
        then=rf"(?:approve|reject) {_THEM}|(?:ارفض|رفض)(?:ها|هم|هما|ه)\b",
    ),
    "people": _asks_for(
        rf"(?!{intents.TASK.pattern})(?:transfer|change|grant|revoke|give|assign|make|promote|demote|remove)\b"
        r".*\b(?:ownership|owner|admins?|administrators?)\b",
        rf"(?!{intents.TASK.pattern})(?:انقل|نقل|غير|تغيير|امنح|منح|أعط\w*|اسحب|سحب|اجعل|عين|تعيين)\b"
        r".*\b(?:ال)?(?:مالك\w*|ملكية|مسؤول\w*|مشرف\w*)\b",
        r"(?:give|grant|revoke|remove|change) .*\b(?:roles?|permissions?|access)\b",
        r"(?:أعط\w*|امنح|منح|غير|تغيير|اسحب|سحب|اجعل|تعيين) .*\b(?:ال)?(?:دور|صلاحية|صلاحيات|وصول)\b",
    ),
    "settings": _asks_for(
        *(
            r"(?:change|open|edit|update|switch|reset) .*\bsettings?\b",
            r"(?:show|open|read|export|clear) .*\baudit log\b",
        ),
        *(
            r"(?:غير|تغيير|عدل|تعديل|افتح|فتح) .*\b(?:ال)?إعدادات",
            r"(?:اعرض|عرض|افتح|فتح|اقرأ|قراءة|تصدير) .*سجل التدقيق",
        ),
    ),
    "project": _asks_for(
        # The first "to" is enough. To try each of them takes long in a long line.
        r"(?:move|transfer) (?>\S+-\d+|(?:(?:this|these|the|all|my) )*(?:work )?items?)\b"
        r"(?>.*? (?:to|into) ).*\bproject\b",
        r"(?:انقل|نقل) (?>\S+-\d+|(?:هذا |هذه |كل )*(?:ال)?(?:عنصر|عناصر)\b)(?>.*? إلى ).*\b(?:ال)?مشروع\b",
    ),
}


def never(text):
    """The key in `NEVER` of what a sentence asks for, or None."""
    line = _first_line(text)
    return next((reason for reason, wish in NEVER.items() if wish.search(line)), None)


def kind(text, mode, where):
    """`help`, `find`, `do` or `summary`. `mode` is what the person chose in the panel, and it wins.

    Only the first line decides. What follows it are pasted notes.
    """
    if mode:
        return mode
    line = _first_line(text)
    if approvals.matches(text.strip().partition("\n")[0]):
        return DO
    if HOW.match(line) or (MAYBE_HOW.match(line) and help.search(line)):
        return HELP
    if ASK_TO_CREATE.match(line) or intents.parse(text.strip().partition("\n")[0]):
        return DO
    if QUESTION.search(line) or FIND_WORDS.match(line):
        return FIND
    named = set(ITEM_CODE.findall(line))
    if SUMMARIZE.match(line) and (len(named) == 1 or (not named and where.get("item"))):
        return SUMMARY
    return DO


def _first_line(text):
    return PLEASE.sub("", same_spelling(text.strip().partition("\n")[0]))
