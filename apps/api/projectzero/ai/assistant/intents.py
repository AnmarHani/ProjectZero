# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Requests the app can recognize without sending anything to a task model.

Only the first line typed by the person is considered. Source text and model answers cannot
select an organization action, even when the caller is an administrator.
"""

import re

from projectzero.ai.spelling import MARKS, SAME_LETTER

INTRO = re.compile(
    r"^(?:(?:please|can you|could you|would you|i (?:want|need)(?: you)? to|"
    r"من فضلك|هل يمكنك|ممكن|اريد(?! (?:قسما?|اداره)\b)|يرجي|الرجاء)[ ,،]+)+",
    re.I,
)
CREATE_EN = r"(?:create|make|add|set up|start)(?: (?:me|for me))?(?: (?:a|an|the))?(?: new)? "
CREATE_AR = r"(?:انشئ|انشاء|اضف|اضافه|اعمل|سوي)(?: لي)? (?:ال)?"
CREATE = rf"(?:{CREATE_EN}|{CREATE_AR})"
REQUEST_EN = rf"(?:{CREATE_EN}|i (?:want|need) (?:an? )?(?:new )?|new )"
DEPARTMENT = re.compile(
    rf"(?:{REQUEST_EN}(?:department|dept)(?: for me)?|"
    rf"(?:{CREATE_AR}|(?:اريد|تضيف|تنشئ)(?: لي)? (?:ال)?)(?:قسما?|اداره)(?: جديد[ها]?)?)\b"
    r"(?:[ ,،]+(?:called|named|with (?:the )?name(?: of)?|باسم|اسمه|اسمها|يسمي|تسمي)\b)?[ :،,-]*",
    re.I,
)
# The name can come first, but a task to call the HR department is still a task.
NAME_WORD = r"(?!tasks?\b|work items?\b|to\b|for\b)[\w&’'-]+"
NAME_FIRST = re.compile(
    rf'{REQUEST_EN}(?P<name>"[^"]+"|“[^”]+”|{NAME_WORD}(?: {NAME_WORD}){{0,5}}) (?:department|dept)\b',
    re.I,
)
ADMIN = re.compile(
    r"(?:(?:invite|remove|disable|deactivate|activate|suspend|promote|demote|grant|revoke|reset|assign|change|edit|update|"
    r"rename|create|add|make|manage|set up|transfer|give)\b.*\b(?:ownership|owners?|admins?|administrators?|users?|"
    r"members?|accounts?|roles?|"
    r"permissions?|departments?|passwords?|teams?|user access|workspace settings)|"
    r"(?:اضف|عدل|عطل|احذف|غير|انشئ|ادع|اداره|امنح|انقل|نشط|اجعل|عين|اسحب)\b.*"
    r"(?:ال)?(?:مستخدم|مدير|مشرف|حساب|صلاحيات|فريق|قسم|عضو|اعضاء|مالك|ملكيه|مسؤول)\w*)\b",
    re.I,
)
# Match the object of the verb. "Assign WEB-12 to the admin" and "assign the admin role to Sara" differ here.
ITEM_CODE = r"[^\W\d_]\w{0,11}-\d+"
TASK = re.compile(
    rf"(?:{CREATE}(?:(?:personal|project|department) )?(?:tasks?|work items?|مهمه|مهام|عنصر عمل)|"
    r"(?:give|assign|transfer|move|change|update|edit|rename) (?:(?:all|every|the|these|this|my|a) ){0,3}"
    rf"(?:(?:personal|project|open) )?(?:tasks?|work items?|{ITEM_CODE})|"
    r"(?:انقل|نقل|غير|تغيير|عدل|اعط|امنح|اسند|عين|تعيين) (?:(?:كل|جميع|هذه|هذا) )?(?:ال)?"
    rf"(?:مهمه|مهمتي|مهام|مهامي|عنصر عمل|عناصر العمل|{ITEM_CODE}))\b",
    re.I,
)
TEMPLATE_NEW = re.compile(
    rf"(?:{REQUEST_EN}(?:(?:task|work item) )?template|{CREATE_AR}قالبا?(?: مهمه)?(?: جديدا?)?)\b", re.I
)
REQUEST_CREATE = re.compile(rf"(?:{CREATE_EN}request(?! (?:type|form|template|workflow)s?\b)|{CREATE_AR}طلبا?)\b", re.I)
TEMPLATE_USE = re.compile(
    rf"(?:(?:{REQUEST_EN}(?:tasks?|work items?)(?: (?:named|called) (?P<title>.+?))? (?:from|using|with)|use|apply|"
    rf"run|start|(?:tasks?|work items?) from) (?:the |a |an |my )?(?:(?P<before>[\w -]{{1,72}}) )?template|"
    rf"(?:{CREATE_AR}(?:مهمه|مهام|عنصر عمل)(?: باسم (?P<ar_title>.+?))? (?:من|باستخدام)|استخدم|شغل|طبق) (?:ال)?قالب)\b",
    re.I,
)
TEMPLATE_NAME = re.compile(r"^[ ,،:]*(?:(?:called|named|باسم|اسمه|يسمي)\b[ ,،:]*)?", re.I)
CAPABILITIES = re.compile(
    r"(?:what (?:can you do|can i ask you|actions (?:are available|do you support))(?: for me)?|"
    r"(?:list|show)(?: me)? (?:your )?(?:capabilities|actions)|help|"
    r"(?:ماذا|ما الذي|وش) (?:يمكنك|تستطيع|تقدر) (?:ان )?(?:تفعل[ه]?|فعله|تسوي[ه]?)|"
    r"ما (?:هي )?(?:قدراتك|امكانياتك)|مساعده)",
    re.I,
)
UNCLEAR = re.compile(
    r"(?:(?:create|make|add|do|set up|start|change|update|fix)(?: (?:it|this|that|one|something|a new one))?|"
    r"(?:انشئ|انشاء|اضف|اعمل|سوي|عدل|نفذ)(?: هذا| شيئا|ها|ه)?|(?:hi|hello|help me|مرحبا|ساعدني))",
    re.I,
)
MISSING_TITLE = re.compile(
    CREATE + r"(?:(?:(?:personal|project) )?(?:task|work item)|مهمه(?: شخصيه)?|عنصر عمل)(?: (?:called|named|باسم))?",
    re.I,
)
UNSUPPORTED = re.compile(
    rf"(?:{CREATE}|"
    r"(?:change|update|rename|edit|remove|archive|share|schedule|invite|move|عدل|غير|شارك|انقل) (?:the |my |ال)?)"
    r"(?:projects?|dashboards?|widgets?|docs?|documents?|pages?|lists?|modules?|sprints?|cycles?|goals?|meetings?|"
    r"teams?|departments?|users?|members?|folders?|roles?|requests?|fields?|views?|templates?|"
    r"stickies|sticky(?: note)?|"
    r"مشروعا?|لوحه|فريقا?|اجتماعا?|مجلدا?|طلبا?|مستندا?|قسما?|هدفا?|قائمه|مستخدما?|عضوا?|صفحه)\b",
    re.I,
)


def parse(sentence):
    """Return a local intent with any supplied fields, or None for the usual task planner."""
    original = " ".join(sentence.split()).rstrip(" ?؟!.,،")
    # Compare unaccented letters, then slice the original spelling (including Arabic diacritics).
    positions = [i for i, c in enumerate(original) if not MARKS.match(c)]
    plain = "".join(original[i] for i in positions).translate(SAME_LETTER)
    start = INTRO.match(plain)
    offset = start.end() if start else 0
    text = plain[offset:]
    if CAPABILITIES.fullmatch(text):
        return "capabilities", {}
    if re.match(rf"{REQUEST_EN}(?:department|dept) (?:tasks?|work items?)\b", text, re.I):
        return None
    if DEPARTMENT.match(text) or NAME_FIRST.match(text) or (not TASK.match(text) and ADMIN.match(text)):
        return "administration", {}
    if match := TEMPLATE_USE.match(text) or TEMPLATE_NEW.match(text):

        def original_part(start, end):
            a, b = start + offset, end + offset
            value = original[positions[a] : positions[b] if b < len(positions) else None] if a < len(positions) else ""
            return value.strip(" \t\"'«»“”,،:") or None

        groups = match.groupdict()
        name = original_part(TEMPLATE_NAME.match(text[match.end() :]).end() + match.end(), len(text))
        if groups.get("before"):
            name = original_part(*match.span("before"))
        title = next((original_part(*match.span(key)) for key in ("title", "ar_title") if groups.get(key)), None)
        return "template", {"action": "use" if match.re is TEMPLATE_USE else "new", "name": name, "title": title}
    if UNCLEAR.fullmatch(text):
        return "intent", {}
    if MISSING_TITLE.fullmatch(text):
        return "title", {}
    if REQUEST_CREATE.match(text):
        return "request", {}
    if UNSUPPORTED.match(text):
        return "unsupported", {}
    return None
