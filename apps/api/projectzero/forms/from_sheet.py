# SPDX-License-Identifier: AGPL-3.0-only

"""A form out of an Excel or CSV file, and the answers in it.

A file holds one of two things. Most hold answers: the first row has the questions and every other row what one person
said, as Microsoft Forms, Google Forms and every other survey tool save them. The kind of a question is guessed from
what stands below it, and a person can correct it. Others hold a list of questions: one in each row, beside its kind and
its options.

`look` shows what would be made of the file, `make` makes it. Nothing is kept in between: the file comes along again.
"""

import re
import secrets
from collections import Counter
from datetime import datetime
from pathlib import PurePath

from django.db import transaction
from django.utils import timezone

from projectzero.core import audit, i18n
from projectzero.core.errors import Invalid
from projectzero.forms import definition, forms, values
from projectzero.forms.form_models import Answer, Form
from projectzero.items.exports import org_zone
from projectzero.items.imports import cells

audit.register_action("form.imported", "form", keys=("rows", "source"))

ANSWERS, QUESTIONS = "answers", "questions"
# What a column can be instead of a question.
SKIP, SENT = "skip", "sent_at"
KINDS = [kind for kind in definition.TYPES if kind not in ("section", "table", "ranking", "file", "person")]
MOST_CHOICE, MOST_DROPDOWN = 6, 50
LONG = 120
_SPLIT = {";": re.compile(r"[;؛\n]"), ",": re.compile(r"[,،\n]")}
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_LINK = re.compile(r"https?://\S+")
_PHONE = re.compile(r"\+?[\d\s()./-]{7,30}")
_CLOCK = re.compile(r"(\d{1,2}):(\d\d)(?::\d\d)?(?:\s*([AaPp])\.?[Mm]\.?)?")
_ARABIC = re.compile(r"[\u0600-\u06ff]")
# The columns that the tools add themselves, as they name them in English and Arabic.
_SENT = {"timestamp", "completion time", "submitted at", "submission date", "طابع زمني", "وقت الإكمال"}
_ADDED = {"id", "#", "start time", "last modified time", "المعرّف", "المعرف", "وقت البدء", "وقت التعديل الأخير"}
# These say who answered, where the tool knew it. They are also names that a question may have.
_WHO = {"name", "email", "الاسم", "البريد الإلكتروني"}
_COUNTED = re.compile(r"how many|number|count|كم|عدد", re.IGNORECASE)
_CALLED = re.compile(r"phone|mobile|هاتف|جوال|موبايل", re.IGNORECASE)

# A list of questions: the names of its columns, and what a person calls the kinds.
_PARTS = {
    "title": {"question", "questions", "السؤال", "سؤال", "الأسئلة"},
    "type": {"type", "kind", "النوع", "نوع السؤال", "نوع"},
    "options": {"options", "choices", "answers", "الخيارات", "خيارات"},
    "required": {"required", "إلزامي", "مطلوب"},
    "help": {"help", "description", "hint", "الوصف", "توضيح", "مساعدة"},
}
_CALLS = {
    "short_text": {"text", "short", "نص"},
    "long_text": {"long", "paragraph", "فقرة"},
    "choice": {"single choice", "multiple choice", "radio", "اختيار واحد", "اختيار"},
    "choices": {"several choices", "checkbox", "checkboxes", "اختيارات متعددة", "عدة خيارات"},
    "dropdown": {"drop-down", "list", "قائمة", "قائمة منسدلة"},
    "yes_no": {"yes/no", "yes or no", "نعم/لا", "نعم أو لا"},
    "number": {"رقم", "عدد"},
    "scale": {"rating", "likert", "مقياس"},
    "stars": {"star", "نجوم"},
    "date": {"تاريخ"},
    "time": {"وقت"},
    "ranking": {"rank", "order", "ترتيب"},
    "email": {"e-mail", "بريد إلكتروني", "البريد الإلكتروني"},
    "phone": {"هاتف", "رقم الهاتف"},
    "link": {"url", "رابط"},
    "section": {"heading", "title", "قسم", "عنوان"},
}


def look(sheet, name, locale, wanted=None):
    """What the file holds and what would be made of it. `wanted` is `{number of the column: {"type", "order"}}`."""
    found = {
        "title": title(name),
        "layout": _layout(sheet),
        "sheet": sheet.sheet,
        "sheets": sheet.sheets,
        "rows": len(sheet.rows),
    }
    if found["layout"] == QUESTIONS:
        items = _listed(sheet)
        return found | {"questions": [{"title": item["title"], "type": item["type"]} for item in items]}
    return found | {"columns": [_shown(column, locale) for column in _columns(sheet, wanted or {}, locale)]}


@transaction.atomic
def make(user, sheet, title, locale, wanted=None, *, with_answers):
    """The form, and the answers with it when they are wanted. A form with answers is closed, so that nobody adds one
    to what was asked somewhere else before its owner opens it."""
    is_list = _layout(sheet) == QUESTIONS
    columns = [] if is_list else [each for each in _columns(sheet, wanted or {}, locale) if each.kind != SKIP]
    items = _listed(sheet) if is_list else [each.question for each in columns if each.question]
    if not any(item["type"] != definition.SECTION for item in items):
        raise Invalid("no_questions", message_key="forms.import_no_questions")
    if len(items) > definition.MOST_ITEMS:
        raise Invalid("too_many_questions", {"limit": definition.MOST_ITEMS}, message_key="forms.import_too_many")
    language = "ar" if _ARABIC.search("".join(item["title"] for item in items)) else "en"
    form = forms.create(user, definition.clean({"title": title, "language": language, "items": items}))
    rows = 0
    if with_answers and columns:
        rows = keep(form, user, _answers(sheet, columns))
    audit.record("form.imported", actor=user, target_id=form.id, after={"rows": rows, "source": "file"})
    return form


def keep(form, user, answers):
    """Publish the form as it is, closed, with answers that were given somewhere else."""
    forms.publish(form, user)
    form.state = Form.State.CLOSED
    form.save()
    rows = [Answer(form=form, version=form.live, **each) for each in answers]
    Answer.objects.bulk_create(rows, batch_size=500)
    return len(rows)


def title(name):
    """That of the file, as a person would write it."""
    return " ".join(PurePath(name or "").stem.replace("_", " ").split())[:300]


def _layout(sheet):
    names = {_plain(name) for name in sheet.names}
    is_list = names & _PARTS["title"] and names & (_PARTS["type"] | _PARTS["options"])
    return QUESTIONS if is_list else ANSWERS


def _plain(text):
    return " ".join(str(text).split()).casefold()


def _id():
    return f"q{secrets.token_hex(4)}"


# A list of questions.


def _listed(sheet):
    names = [_plain(name) for name in sheet.names]
    places = {
        part: next((at for at, name in enumerate(names) if name in known), None) for part, known in _PARTS.items()
    }
    items = []
    for row in sheet.rows:
        given = {part: cells.text(row.cells[at]) if at is not None else "" for part, at in places.items()}
        if given["title"]:
            items.append(_from_list(given))
    return items


def _from_list(given):
    options = [part.strip() for part in re.split(r"[;؛|\n]", given["options"]) if part.strip()]
    if len(options) == 1:
        options = cells.several(given["options"])
    options = list(dict.fromkeys(option[:500] for option in options))
    kind = _kind_called(given["type"]) or ("choice" if len(options) > 1 else "short_text")
    needs_options = "options" in definition.TYPES[kind]
    if needs_options and len(options) < 2:
        kind, needs_options = "short_text", False
    item = {"id": _id(), "type": kind, "title": given["title"][:1000], "help": given["help"][:2000]}
    if kind != definition.SECTION:
        item["required"] = _plain(given["required"]) in cells.YES
    if needs_options:
        item["options"] = _labelled(options[: 20 if kind == "ranking" else definition.MOST_OPTIONS])
    return item


def _kind_called(text):
    called = _plain(text)
    return next((kind for kind, names in _CALLS.items() if called in names | {kind, kind.replace("_", " ")}), None)


def _labelled(labels):
    return [{"id": _id(), "label": label} for label in labels]


# A table of answers.


class Column:
    """One column of the file as a question. `kind` is a type of question, or `SKIP`, or `SENT` for when it was sent."""

    def __init__(self, at, name, found, kind=None, order=None):
        self.at, self.name, self.found = at, name, found
        # Which of `;` and `,` stands between several answers.
        self.mark = ";" if any(";" in cell or "؛" in cell for cell in found if isinstance(cell, str)) else ","
        # Whether the day or the month comes first, where the dates do not tell.
        self.order = order or cells.order_of(found)
        self.asks_order = self.order == "ask" or order is not None
        if self.order not in cells.ORDERS:
            self.order = cells.DAY_FIRST
        self.kind = kind or self._guess()
        self.question = self._question()

    def change(self, kind):
        self.kind = kind
        self.question = self._question()

    @property
    def labels(self):
        return [option["label"] for option in (self.question or {}).get("options", ())]

    def _question(self):
        if self.kind in (SKIP, SENT):
            return None
        item = {"id": _id(), "type": self.kind, "title": self.name[:1000]}
        if self.kind in definition.CHOICES:
            item |= {"options": _labelled(self._found_options()), "other": True}
        if self.kind == "scale":
            low, high = self._range()
            item |= {"low": min(max(low, 0), 1), "high": 5 if high <= 5 else 10}
        if self.kind == "stars":
            item["high"] = min(max(self._range()[1], 5), 10)
        return definition.clean({"items": [item]})["items"][0]

    def read(self, cell):
        """The answer in a cell as `values` takes it. ValueError when it is none for this kind."""
        return getattr(self, f"_{self.kind}", cells.text)(cell)

    def answer(self, cell):
        """The answer in a cell when it passes, or None."""
        if cell is None or self.kind == SKIP:
            return None
        try:
            found = self.read(cell)
        except (ValueError, KeyError):
            return None
        if self.kind == SENT:
            return found
        kept, _ = values.read({"items": [self.question]}, {self.question["id"]: found}, people=None, files=None)
        return kept.get(self.question["id"])

    def left_out(self):
        """How many of the cells are no answer to such a question."""
        return 0 if self.kind == SKIP else sum(self.answer(cell) is None for cell in self.found)

    # What it could be.

    def _guess(self):
        found, texts = self.found, [cells.text(cell) for cell in self.found]
        if not found:
            return "short_text"
        if self._all(self._yes_no) and not all(text.isdigit() for text in texts):
            return "yes_no"
        if not all(isinstance(cell, int | float) for cell in found) and self._all(self._date):
            return "date"
        if self._all(self._time):
            return "time"
        if all(map(_EMAIL.fullmatch, texts)):
            return "email"
        if all(map(_LINK.fullmatch, texts)):
            return "link"
        if _CALLED.search(self.name) and all(map(_PHONE.fullmatch, texts)):
            return "phone"
        if self._all(cells.number):
            return "scale" if self._is_scale() else "number"
        if any("\n" in text or len(text) > LONG for text in texts) and self.mark != ";":
            return "long_text"
        return self._guess_choice(texts)

    def _guess_choice(self, texts):
        """A few answers that come again and again are options to choose from."""
        parts = [part for text in texts for part in self._parts(text)]
        kinds, whole = Counter(parts), Counter(texts)
        if len(parts) > len(texts) and len(kinds) <= 30 and len(kinds) * 2 <= len(parts):
            return "choices"
        if len(whole) > 1 and len(whole) * 2 <= len(texts) and len(whole) <= MOST_DROPDOWN:
            return "choice" if len(whole) <= MOST_CHOICE else "dropdown"
        return "long_text" if any(len(text) > LONG for text in texts) else "short_text"

    def _all(self, read):
        try:
            for cell in self.found:
                read(cell)
        except (ValueError, KeyError):
            return False
        return True

    def _is_scale(self):
        """Marks from 1 to 5 or 0 to 10, and not how many there are of something."""
        low, high = self._range()
        whole = all(float(cells.number(cell)).is_integer() for cell in self.found)
        return whole and len(self.found) >= 5 and low >= 0 and high in (5, 10) and not _COUNTED.search(self.name)

    def _range(self):
        numbers = []
        for cell in self.found:
            try:
                numbers.append(int(float(cells.number(cell))))
            except ValueError:
                continue
        return min(numbers, default=1), max(numbers, default=5)

    def _found_options(self):
        """The options in the order of how many chose them."""
        split = self._parts if self.kind == "choices" else lambda text: [" ".join(text.split())]
        counts = Counter(part[:500] for cell in self.found for part in split(cells.text(cell)))
        first = {}
        for label, _ in counts.most_common():
            first.setdefault(label.casefold(), label)
        return list(first.values())[: definition.MOST_OPTIONS]

    def _parts(self, text):
        return [part.strip() for part in _SPLIT[self.mark].split(text) if part.strip()]

    # Reading one cell.

    def _yes_no(self, cell):
        return cells.yes_or_no(cell)

    def _number(self, cell):
        number = float(cells.number(cell))
        return int(number) if number.is_integer() else number

    _scale = _stars = _number

    def _date(self, cell):
        return cells.day(cell, self.order).isoformat()

    def _time(self, cell):
        found = _CLOCK.fullmatch(cells.text(cell).strip())
        if not found:
            raise ValueError
        hour, minute = int(found[1]), found[2]
        if found[3]:
            hour = hour % 12 + (12 if found[3] in "pP" else 0)
        return f"{hour:02}:{minute}"

    def _choice(self, cell):
        return self._option(" ".join(cells.text(cell).split()))

    _dropdown = _choice

    def _choices(self, cell):
        found = [self._option(part) for part in dict.fromkeys(self._parts(cells.text(cell)))]
        # There is one line for something else, whatever number of things was written.
        others = [one["other"] for one in found if isinstance(one, dict)]
        found = [one for one in found if not isinstance(one, dict)]
        return [*found, {"other": ", ".join(others)[:500]}] if others else found

    def _option(self, text):
        known = {option["label"].casefold(): option["id"] for option in self.question["options"]}
        return known.get(text.casefold()) or {"other": text[:500]}

    def _sent_at(self, cell):
        found = cells.moment(cell, self.order)
        if not isinstance(found, datetime):
            found = datetime(found.year, found.month, found.day, 12)
        return found if timezone.is_aware(found) else timezone.make_aware(found, org_zone())


def _columns(sheet, wanted, locale):
    names = [_plain(name) for name in sheet.names]
    # Only beside each other do these say that a tool added them.
    is_saved = "completion time" in names or "وقت الإكمال" in names or "وقت البدء" in names
    found, has_time = [], False
    for at, name in enumerate(sheet.names):
        filled = [row.cells[at] for row in sheet.rows if row.cells[at] is not None]
        if not name and not filled:
            continue
        given = wanted.get(at, {})
        title = name or i18n.t("forms.import_column", locale, number=at + 1)
        column = Column(at, title, filled, given.get("type"), given.get("order"))
        if not given.get("type"):
            if names[at] in _SENT and not has_time and filled and column._all(column._sent_at):
                column.change(SENT)
            elif is_saved and (
                names[at] in _ADDED
                or (names[at] in _WHO and not filled)
                or set(map(cells.text, filled)) == {"anonymous"}
            ):
                column.change(SKIP)
        has_time = has_time or column.kind == SENT
        found.append(column)
    return found


def _shown(column, locale):
    return {
        "at": column.at,
        "name": column.name,
        "type": column.kind,
        "options": column.labels,
        "order": column.order if column.asks_order and column.kind in ("date", SENT) else None,
        "examples": list(dict.fromkeys(cells.text(cell)[:80] for cell in column.found[:20]))[:3],
        "filled": len(column.found),
        "left_out": column.left_out(),
    }


def _answers(sheet, columns):
    """What `Answer` takes, one for each row with at least one answer."""
    now, zone = timezone.now(), org_zone()
    sent = next((column for column in columns if column.kind == SENT), None)
    for row in sheet.rows:
        kept = {}
        for column in columns:
            if column.question and (found := column.answer(row.cells[column.at])) is not None:
                kept[column.question["id"]] = found
        if kept:
            at = (sent and sent.answer(row.cells[sent.at])) or now
            yield {"values": kept, "sent_at": at, "day": at.astimezone(zone).date()}
