# SPDX-License-Identifier: AGPL-3.0-only

"""Names as they are compared, and the names that columns have in files from here and from elsewhere."""

import unicodedata

from projectzero.core import i18n

# Field -> the text that names its column in our own exports.
OWN = {
    "title": "exports.column_title",
    "description": "imports.column_description",
    "state": "exports.column_state",
    "priority": "exports.column_priority",
    "assignee": "exports.column_assignee",
    "start_date": "exports.column_start_date",
    "due_date": "exports.column_due_date",
    "labels": "exports.column_labels",
    "id": "exports.column_id",
    "parent": "exports.column_parent",
    "estimate": "exports.column_estimate",
    "effort": "exports.column_effort",
    "modules": "exports.column_modules",
    "cycle": "exports.column_cycle",
    "type": "imports.column_type",
}
# What other programs call them.
ALSO = {
    "title": "name, task, task name, task title, work item, summary, subject, الاسم, المهمة, اسم المهمة, عنوان المهمة, "
    "الموضوع",
    "description": "details, notes, التفاصيل, الملاحظات, ملاحظات",
    "state": "state, stage, progress status, المرحلة, حالة المهمة",
    "priority": "importance, الأهمية",
    "assignee": "assignee, assigned to, who, owner, responsible, email, المكلف, المسؤول, المسند إليه, "
    "البريد الإلكتروني",
    "start_date": "start, starts, start on, begin date, planned start, البدء, البداية, تاريخ البداية",
    "due_date": "due, due on, deadline, end, end date, finish, finish date, target date, الاستحقاق, الموعد, "
    "الموعد النهائي, النهاية, تاريخ الانتهاء, تاريخ النهاية",
    "labels": "label, tags, tag, وسم, الوسم, العلامات",
    "id": "number, no, #, key, task id, issue key, wbs, الرقم, رقم, رقم المهمة",
    "parent": "parent task, parent id, parent number, parent work item, المهمة الأم, المهمة الأصل, المهمة الرئيسية",
    "estimate": "points, story points, النقاط",
    "effort": "estimated time, time estimate, original estimate, estimated hours, hours, duration, الوقت المقدر, "
    "الساعات المقدرة, الساعات, المدة",
    "modules": "module, الوحدة",
    "cycle": "sprint, iteration",
    "type": "type, task type, issue type, work item type, النوع, نوع المهمة",
}
# Who made a work item. No field takes that, and it is not who does the work.
MAKER = "created by, creator, author, reporter, reported by, أنشأه, المنشئ, أنشئ بواسطة, مقدم الطلب"
_SAME = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ـ": "", "_": " ", "-": " "})


def plain(text):
    """The text as it is compared: without case, marks on letters, and spaces that say nothing. Arabic letters that
    people write in two ways are one."""
    text = str(text).translate(_SAME)
    text = "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char))
    return " ".join(text.casefold().split()).strip(" :*")


def of_field(key):
    """Every name of one of Plane's fields, as compared."""
    found = [i18n.t(OWN[key], locale) for locale in i18n.LOCALES] if key in OWN else []
    return {plain(name) for name in (*found, *ALSO.get(key, "").split(","))} - {""}


def is_maker(name):
    return plain(name) in map(plain, MAKER.split(","))


def match(columns, fields):
    """`{column: field key}` for the columns whose name is that of a field. `fields` is `{key: names as compared}`, in
    the order in which they are asked. Each field is taken once, by the first column with its name."""
    found = {}
    for key, names in fields.items():
        for column, name in enumerate(columns):
            if column not in found and plain(name) in names:
                found[column] = key
                break
    return found
