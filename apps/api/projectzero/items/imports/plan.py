# SPDX-License-Identifier: AGPL-3.0-only

"""From the rows of a file to the work items to make. Nothing is written here.

    plan = Plan(sheet, offer, options)
    plan.rows       # every row, with what it gives, how that reads, and its problems
    plan.named      # names in the file that the project does not have, and how many rows have each

The preview, the list of problems and the job all use it, so what the person saw is what is made. A row with a problem
that is not a warning cannot become a work item, and neither can the rows below it in the tree.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from typing import NamedTuple

from django.db.models import Q
from django.utils.html import escape

from projectzero.core import calendar, i18n
from projectzero.items import effort, exports, fields
from projectzero.items.imports import cells, names
from projectzero.items.imports.offer import DAYS
from projectzero.org import access
from plane.db.models import Issue

LONGEST_TITLE = 255
LONGEST_NAME = 255
# In the place of a choice: make it, or leave the field empty.
NEW, EMPTY = "new", ""
WARNINGS = {"title_twice", "title_exists"}
_ADDRESS = re.compile(r"(?<![^\s<>,;،؛()])[^\s<>,;،؛()]+@[^\s<>,;،؛()]+")
_REF = re.compile(r"([A-Z0-9]{1,12})-(\d{1,9})", re.IGNORECASE)


class Problem(NamedTuple):
    row: int
    # Of the file, or None when the whole row has it.
    column: int | None
    code: str
    value: str = ""

    @property
    def is_warning(self):
        return self.code in WARNINGS


@dataclass
class Planned:
    number: int
    # {field key: value}: an ID or a list of them for a choice, and for a custom field what `values.set` takes.
    values: dict = field(default_factory=dict)
    # {field key: how it reads}
    shown: dict = field(default_factory=dict)
    # ("row", number) of the file, ("item", ID), or None.
    parent: tuple | None = None
    problems: list = field(default_factory=list)

    @property
    def is_wrong(self):
        return any(not problem.is_warning for problem in self.problems)


def automatic(sheet, offer):
    """`{column: field key}` by the names of the columns. When none is called like the assignees, the first unknown one
    with the email addresses of members is theirs."""
    found = names.match(sheet.names, {key: one.names for key, one in offer.fields.items()})
    if "assignee" not in found.values():
        for column, name in enumerate(sheet.names):
            if column not in found and not names.is_maker(name) and _holds_members(sheet, column, offer):
                return found | {column: "assignee"}
    return found


def _holds_members(sheet, column, offer):
    """Whether at least four in five of the filled cells name members, and nobody else."""
    filled = [_ADDRESS.findall(cells.text(row.cells[column])) for row in sheet.rows if row.cells[column] is not None]
    known = [called for called in filled if called and all(offer.find("assignee", one) for one in called)]
    return bool(filled) and len(known) >= 0.8 * len(filled)


class Plan:
    """`options` holds `columns` as `{column: field key}`, `dates` as `{column: "dmy" or "mdy"}`, and `values` as
    `{column: {name in the file: ID of a choice, "new" or ""}}`."""

    def __init__(self, sheet, offer, options):
        self.sheet, self.offer = sheet, offer
        self.columns = {
            column: offer.fields[key]
            for column, key in options["columns"].items()
            if key in offer.fields and column < len(sheet.names)
        }
        self.given_order, self.answers = options.get("dates") or {}, options.get("values") or {}
        # The same options with what was found out about the file, so that the next reading is this one.
        self.options = options | {name: getattr(sheet, name) for name in ("sheet", "encoding", "separator")}
        # The columns whose dates can be read in two ways, and how each column of dates is read.
        self.asked = set()
        self.orders = {column: self._order(column) for column, one in self.columns.items() if one.is_day}
        # {(column, name in the file): number of rows}, also of those that the person has said something about.
        self.named = Counter()
        # {field key: {name as compared: name in the file}}: what is made with the import.
        self.new = defaultdict(dict)
        self._makes = {one.key: offer.may_make(one.key) for one in self.columns.values() if one.has_choices}
        self._related = self._relations()
        # The errors of Excel in the columns that are used, by row.
        self._errors = defaultdict(list)
        for problem in sheet.problems:
            if problem.column in self.columns:
                self._errors[problem.row].append(Problem(*problem))
        self.rows = [self._row(row) for row in sheet.rows]
        self._parents()
        self._titles()
        self._below_wrong()

    @property
    def has_title(self):
        return any(one.key == "title" for one in self.columns.values())

    @property
    def undecided(self):
        """The columns of which nobody has said yet how their dates are read."""
        return [column for column, order in self.orders.items() if order == "ask"]

    @property
    def ready(self):
        return [row for row in self.rows if not row.is_wrong]

    def may_make(self, column, name):
        return self._makes[self.columns[column].key] and len(name) <= LONGEST_NAME

    def _order(self, column):
        found = cells.order_of(row.cells[column] for row in self.sheet.rows)
        if found != "ask":
            return found
        self.asked.add(column)
        return self.given_order.get(column, "ask")

    # One row

    def _row(self, row):
        planned = Planned(row.number, problems=[*self._errors[row.number]])
        for column, one in self.columns.items():
            cell = row.cells[column]
            try:
                value, shown = self._value(one, column, cell)
            except (cells.Wrong, fields.Bad) as wrong:
                planned.problems.append(Problem(row.number, column, wrong.code, cells.text(cell)))
                planned.shown[one.key] = cells.text(cell)
                continue
            if value is not None:
                planned.values[one.key], planned.shown[one.key] = value, shown
        self._days(planned)
        return planned

    def _value(self, one, column, cell):
        """`(value, how it reads)` for one cell, `(None, "")` when it gives nothing."""
        if cell is None:
            if one.key == "title":
                raise cells.Wrong("title_missing")
            if one.field and one.field.required:
                raise fields.Bad("required")
            return None, ""
        written = cells.text(cell)
        if one.has_choices:
            return self._chosen(one, column, cell)
        if one.is_day:
            return self._moment(one, column, cell)
        if one.field:
            return self._custom(one, cell)
        if one.key == "title":
            title = " ".join(written.split())
            if len(title) > LONGEST_TITLE:
                raise cells.Wrong("title_too_long")
            return title, title
        if one.key == "effort":
            return self._effort(written)
        if one.key == "description":
            return _paragraphs(written), written
        return written, written

    @cached_property
    def _zone(self):
        return exports.org_zone()

    @cached_property
    def _a_day(self):
        return calendar.minutes_a_day()

    def _effort(self, written):
        """A number alone counts hours, as our own export writes it."""
        minutes = effort.parse(written, self._a_day)
        if minutes is None:
            raise cells.Wrong("not_a_duration")
        alone = written.replace(".", "", 1).isdigit()
        return minutes or None, i18n.t("imports.hours", self.offer.locale, hours=written) if alone else written

    def _chosen(self, one, column, cell):
        """Every name in the cell as a choice of the field. The whole cell is tried first, because a name may have a
        comma in it."""
        whole = " ".join(cells.text(cell).split())
        if one.is_people and (addresses := _ADDRESS.findall(whole)):
            # Also "Sara Ali <sara@example.com>", and several with nothing but spaces between them.
            called = addresses if one.takes_several else addresses[:1]
        elif not one.takes_several or self.offer.find(one.key, whole) or whole in self.answers.get(column, {}):
            called = [whole]
        else:
            called = cells.several(cell)
        chosen, shown, missing = [], [], False
        for name in called:
            id = self._choice(one, column, name)
            if id is None:
                missing = True
            elif id != EMPTY and id not in chosen:
                chosen.append(id)
                known = self.offer.choices[one.key].get(id)
                shown.append(known.label if known else name)
        if missing:
            raise cells.Wrong("unknown_person" if one.is_people else "unknown_name")
        if not chosen:
            if one.field and one.field.required:
                raise fields.Bad("required")
            return None, ""
        return (chosen if one.takes_several else chosen[0]), ", ".join(shown)

    def _choice(self, one, column, name):
        """An ID, "" to leave the name out, or None while nobody said what it means."""
        if id := self.offer.find(one.key, name):
            return id
        self.named[column, name] += 1
        answer = self.answers.get(column, {}).get(name)
        if answer == NEW and self.may_make(column, name):
            self.new[one.key].setdefault(names.plain(name), name)
            return f"{NEW}:{names.plain(name)}"
        if answer == EMPTY or answer in self.offer.choices[one.key]:
            return answer
        return None

    def _moment(self, one, column, cell):
        order = self.orders[column]
        if order == "ask":
            # Said once for the column, not for each of its rows.
            return None, ""
        if one.type != "datetime":
            found = cells.day(cell, order, self._zone).isoformat()
            return found, found
        found = cells.moment(cell, order)
        if not isinstance(found, datetime):
            found = datetime(found.year, found.month, found.day)
        shown = found.isoformat(sep=" ", timespec="minutes")
        if found.tzinfo is None:
            found = found.replace(tzinfo=self._zone)
        return found.isoformat(), shown

    def _custom(self, one, cell):
        match one.type:
            case "number" | "money" | "rating":
                raw = cells.number(cell)
            case "progress":
                raw = cells.percentage(cell)
            case "checkbox":
                raw = cells.yes_or_no(cell)
            case "relation":
                raw = self._related.get(cells.text(cell).upper())
                if raw is None:
                    raise fields.Bad("unknown_item")
            case _:
                raw = cells.text(cell)
        fields.clean(one.type, raw, (), one.field.config)
        shown = cells.text(cell)
        if one.type == "checkbox":
            shown = i18n.t("exports.yes" if raw else "exports.no", self.offer.locale)
        elif one.type == "progress":
            shown = f"{raw}%"
        return raw, shown

    def _relations(self):
        """`{"WEB-12": ID}` for the related items that the person may open."""
        columns = [column for column, one in self.columns.items() if one.type == "relation"]
        wanted = {cells.text(row.cells[column]).upper() for row in self.sheet.rows for column in columns}
        return _items(wanted, self.offer.person.id) if columns else {}

    def _days(self, planned):
        start, due = (planned.values.get(key) for key in DAYS)
        if start and due and start > due:
            planned.problems.append(Problem(planned.number, self._column("due_date"), "start_after_due", due))

    def _column(self, key):
        return next((column for column, one in self.columns.items() if one.key == key), None)

    # The rows together

    def _parents(self):
        """A parent is named by its number in the file or in the project, or by its title. The file comes first."""
        column = self._column("parent")
        if column is None:
            return
        numbers, titles = defaultdict(list), defaultdict(list)
        for row in self.rows:
            if number := row.values.get("id"):
                numbers[names.plain(number)].append(row.number)
            if title := row.values.get("title"):
                titles[names.plain(title)].append(row.number)
        wanted = {row.values["parent"] for row in self.rows if row.values.get("parent")}
        here = Issue.issue_objects.filter(project=self.offer.project)
        prefix = f"{self.offer.project.identifier}-".upper()
        items = {ref: id for ref, id in _items(wanted, None, here).items() if ref.startswith(prefix)}
        named = defaultdict(list)
        for id, title in here.filter(name__in=wanted).values_list("id", "name"):
            named[title].append(id)

        for row in self.rows:
            if not (name := row.values.get("parent")):
                continue
            called = names.plain(name)
            others = [number for number in titles[called] if number != row.number]
            for kind, found in (
                ("row", numbers[called]),
                ("item", [items[name.upper()]] if name.upper() in items else []),
                ("row", others),
                ("item", named[name]),
            ):
                if found:
                    break
            if len(found) == 1:
                row.parent = (kind, found[0])
            else:
                row.problems.append(Problem(row.number, column, "parent_unclear" if found else "parent_missing", name))
        self._circles(column)

    def _circles(self, column):
        above = {row.number: row.parent[1] for row in self.rows if row.parent and row.parent[0] == "row"}
        # Rows that lead to a row without a parent in the file are fine. What is left runs in a circle or into one.
        fine = {row.number for row in self.rows if row.number not in above}
        below = _below(above)
        waiting = list(fine)
        while waiting:
            found = below[waiting.pop()]
            fine.update(found)
            waiting.extend(found)
        for row in self.rows:
            if row.number not in fine:
                row.parent = None
                row.problems.append(Problem(row.number, column, "parent_circle", row.values["parent"]))

    def _titles(self):
        column = self._column("title")
        titles = {row.number: row.values.get("title") for row in self.rows if row.values.get("title")}
        count = Counter(titles.values())
        here = Issue.issue_objects.filter(project=self.offer.project, name__in=count)
        there = set(here.values_list("name", flat=True))
        for row in self.rows:
            title = titles.get(row.number)
            if title and count[title] > 1:
                row.problems.append(Problem(row.number, column, "title_twice", title))
            elif title in there:
                row.problems.append(Problem(row.number, column, "title_exists", title))

    def _below_wrong(self):
        """What hangs below a row that cannot be made cannot be made either."""
        rows = {row.number: row for row in self.rows}
        below = _below({row.number: row.parent[1] for row in self.rows if row.parent and row.parent[0] == "row"})
        waiting = [row.number for row in self.rows if row.is_wrong]
        while waiting:
            for number in below[waiting.pop()]:
                row = rows[number]
                if not row.is_wrong:
                    called = row.values["parent"]
                    row.problems.append(Problem(number, self._column("parent"), "parent_left_out", called))
                    waiting.append(number)

    def parents_first(self):
        """The rows that can be made, each after the one above it, and otherwise in the order of the file."""
        below = _below({row.number: row.parent[1] for row in self.ready if row.parent and row.parent[0] == "row"})
        rows = {row.number: row for row in self.ready}
        level = [row.number for row in self.ready if not (row.parent and row.parent[0] == "row")]
        while level:
            yield from (rows[number] for number in level)
            level = [number for above in level for number in below[above]]


def _below(above):
    """`{number: the numbers right below it}` from `{number: the one above it}`."""
    below = defaultdict(list)
    for number, parent in above.items():
        below[parent].append(number)
    return below


def _items(wanted, user_id, rows=None):
    """`{"WEB-12": ID}` for the numbers that stand for a work item, of `rows` or of all that the person may open."""
    pairs = {(found[1].upper(), int(found[2])) for ref in wanted if (found := _REF.fullmatch(ref))}
    if not pairs:
        return {}
    where = Q(project__identifier__in={code for code, _ in pairs}, sequence_id__in={number for _, number in pairs})
    found = {
        (code, number): id
        for id, code, number in (Issue.objects if rows is None else rows)
        .filter(where)
        .values_list("id", "project__identifier", "sequence_id")
        if (code, number) in pairs
    }
    if rows is None:
        visible = access.visible_issue_ids(user_id, set(found.values()))
        found = {pair: id for pair, id in found.items() if id in visible}
    return {f"{code}-{number}": str(id) for (code, number), id in found.items()}


def _paragraphs(text):
    """Text as a description: an empty line begins a paragraph. What looks like HTML in it stays text."""
    parts = [part.strip() for part in re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n"))]
    return "".join(f"<p>{escape(part).replace(chr(10), '<br>')}</p>" for part in parts if part)
