# SPDX-License-Identifier: AGPL-3.0-only

"""What a list of work items shows, as an Excel or CSV file.

The rows are found as Plane's lists find them: the same start, the same two filters and the same order, from the query
that the list itself sends. So the file holds what the person sees, and nothing they may not open. Nothing is kept on
the server: the file is the answer.
"""

import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.db.models import Count, F, Func, OuterRef, Q, Subquery
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT
from projectzero.items import effort, field_access, field_files, item_values, second_names
from projectzero.items.field_models import FieldOption
from projectzero.items.view_sharing import visible_to as visible_views
from projectzero.org.access.places import is_queue_project
from projectzero.org.models import Department
from plane.db.models import (
    Cycle,
    CycleIssue,
    FileAsset,
    Issue,
    IssueAssignee,
    IssueLabel,
    IssueLink,
    IssueView,
    Module,
    ModuleIssue,
    ProjectMember,
    User,
)
from plane.utils.csv_utils import sanitize_csv_value
from plane.utils.filters import ComplexFilterBackend, IssueFilterSet
from plane.utils.issue_filters import issue_filters
from plane.utils.order_queryset import order_issue_queryset

MOST_ROWS = 20_000
FORMATS = ("xlsx", "csv")
FIELD_PREFIX = "customproperty_"
# Plane's columns of the table, in its order (`SPREADSHEET_PROPERTY_LIST`).
COLUMNS = (
    "state",
    "priority",
    "assignee",
    "labels",
    "modules",
    "cycle",
    "start_date",
    "due_date",
    "estimate",
    "effort",
    "logged",
    "created_on",
    "updated_on",
    "link",
    "attachment_count",
    "sub_issue_count",
)
# In hours, so that a sheet can add them up.
_TIMES = {"effort", "logged"}
GUEST = 5
CHUNK = 1000
WIDEST, NARROWEST, MEASURED_ROWS = 60, 8, 200
JOIN = ", "


class Export(SimpleNamespace):
    """`name` names the file; `rows` are lists of cells; `headers` are the column names. `sheet` names the sheet, if it
    holds something else than work items."""

    sheet = None


def build(user, given):
    """`given` is the checked body of `POST /api/pz/exports/work-items/`. Raises NotFound or Invalid."""
    locale = i18n.locale_of(user)
    start, name, project_ids = _start(user, given)
    params = _query(given.get("params") or {})
    queryset = ComplexFilterBackend().filter_queryset(
        None, start, SimpleNamespace(filterset_class=IssueFilterSet), filter_data=params.get("filters") or {}
    )
    queryset = queryset.filter(**issue_filters(params, "GET")).distinct()
    count = queryset.count()
    if count > MOST_ROWS:
        raise Invalid("too_many_rows", {"count": count, "limit": MOST_ROWS}, message_key="exports.too_many_rows")
    hidden = field_files.hidden_files(user.id, issues=queryset.values("id"))
    ordered, _ = order_issue_queryset(_counted(queryset, hidden), params.get("order_by") or "-created_at")
    ids = list(dict.fromkeys(ordered.values_list("id", flat=True)))

    with_parent = params.get("sub_issue") == "true"
    # A list keeps its choice of the two times as it keeps those of the custom fields.
    asked = {column.removeprefix(FIELD_PREFIX) for column in given.get("columns") or ()}
    plane_columns = [column for column in COLUMNS if column in asked]
    fields = asked_fields(user, project_ids, given.get("columns") or ())
    headers = [_t("column_id", locale), _t("column_title", locale)]
    headers += [_t("column_parent", locale)] if with_parent else []
    headers += [_t(f"column_{column}", locale) for column in plane_columns]
    headers += [field_header(field, locale) for field in fields]

    rows = []
    for at in range(0, len(ids), CHUNK):
        rows += _rows(user, ids[at : at + CHUNK], plane_columns, fields, with_parent and project_ids, locale)
    return Export(name=name or _t("file_name", locale), headers=headers, rows=rows, locale=locale, count=len(rows))


def write(export, file_format):
    """(bytes, content type, extension)."""
    if file_format == "csv":
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow([sanitize_csv_value(header) for header in export.headers])
        for row in export.rows:
            writer.writerow([as_text(cell) for cell in row])
        # The byte-order mark tells Excel that the file is UTF-8, so Arabic reads correctly.
        return out.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", "csv"
    return _workbook(export), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"


def _start(user, given):
    """(the work items the list starts from, the name of what is exported, the IDs of the projects in it)."""
    project_id = given.get("project")
    if not project_id:
        return _workspace(user, given)
    membership = (
        ProjectMember.objects.filter(
            project_id=project_id, member_id=user.id, is_active=True, project__deleted_at__isnull=True
        )
        .select_related("project")
        .first()
    )
    if not membership or is_queue_project(project_id):
        raise NotFound()
    project = membership.project
    items = Issue.issue_objects.filter(project_id=project_id)
    name = project.name
    if cycle_id := given.get("cycle"):
        cycle = Cycle.objects.filter(id=cycle_id, project_id=project_id).first()
        if not cycle:
            raise NotFound()
        items = items.filter(issue_cycle__cycle_id=cycle_id, issue_cycle__deleted_at__isnull=True)
        name = cycle.name
    if module_id := given.get("module"):
        module = Module.objects.filter(id=module_id, project_id=project_id).first()
        if not module:
            raise NotFound()
        items = items.filter(issue_module__module_id=module_id, issue_module__deleted_at__isnull=True)
        name = module.name
    if view := _view(user, given.get("view"), project_id=project_id):
        name = view.name
    if membership.role == GUEST and not project.guest_view_all_features:
        items = items.filter(created_by_id=user.id)
    return items, name, [project.id]


def _workspace(user, given):
    """A workspace view: every project the person is an active member of, with Plane's guest rule per project."""
    queues = Department.objects.exclude(queue_project=None).values("queue_project")
    items = Issue.issue_objects.filter(
        Q(project__project_projectmember__role=GUEST, project__guest_view_all_features=True)
        | Q(project__project_projectmember__role=GUEST, created_by_id=user.id)
        | Q(project__project_projectmember__role__gt=GUEST),
        project__project_projectmember__member_id=user.id,
        project__project_projectmember__is_active=True,
        project__deleted_at__isnull=True,
    ).exclude(project_id__in=queues)
    view = _view(user, given.get("view"), project__isnull=True)
    projects = ProjectMember.objects.filter(
        member_id=user.id, is_active=True, project__deleted_at__isnull=True
    ).exclude(project_id__in=queues)
    return items, view and view.name, list(projects.values_list("project_id", flat=True))


def _view(user, view_id, **where):
    """Use the saved name only while the reader can still open this view."""
    if not view_id:
        return None
    return IssueView.objects.filter(visible_views(user.id), id=view_id, **where).first()


def _query(params):
    """The list's query as Plane reads it from an address: every value as text."""

    def text(value):
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, list | tuple):
            return ",".join(text(each) for each in value)
        return value if isinstance(value, str | dict) else str(value)

    return {key: text(value) for key, value in params.items() if value is not None}


def _counted(queryset, hidden_files):
    """The counts that the list orders by, as Plane's list adds them, without the files that the person may not see."""
    return queryset.annotate(
        cycle_id=Subquery(
            CycleIssue.objects.filter(issue=OuterRef("id"), deleted_at__isnull=True).values("cycle_id")[:1]
        ),
        link_count=IssueLink.objects.filter(issue=OuterRef("id"))
        .order_by()
        .annotate(count=Func(F("id"), function="Count"))
        .values("count"),
        attachment_count=FileAsset.objects.filter(
            issue_id=OuterRef("id"), entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
        )
        .exclude(id__in=hidden_files)
        .order_by()
        .annotate(count=Func(F("id"), function="Count"))
        .values("count"),
        sub_issues_count=Issue.issue_objects.filter(parent=OuterRef("id"))
        .order_by()
        .annotate(count=Func(F("id"), function="Count"))
        .values("count"),
    )


def asked_fields(user, project_ids, columns):
    """The custom fields asked for that the person may see in at least one of the projects, in the order asked."""
    asked = [column.removeprefix(FIELD_PREFIX) for column in columns if column.startswith(FIELD_PREFIX)]
    if not asked:
        return []
    visible = {}
    for project_id in project_ids:
        visible |= field_access.visible_fields(user.id, {PROJECT: project_id})
    return [visible[id] for id in dict.fromkeys(asked) if id in visible]


def field_header(field, locale):
    title = i18n.label(field.name_en, field.name_ar, locale)
    if field.type == "money" and (currency := field.config.get("currency")):
        return f"{title} ({currency})"
    return title


def _rows(user, ids, plane_columns, fields, parents_from, locale):
    """`parents_from` holds the projects whose items may be named as a parent, or is empty when there is no such
    column."""
    hidden_files = field_files.hidden_files(user.id, issues=ids)
    items = {
        item.id: item
        for item in Issue.objects.filter(id__in=ids)
        .select_related("project", "state", "estimate_point", "parent__project")
        .annotate(
            link_total=Count("issue_link", filter=Q(issue_link__deleted_at__isnull=True), distinct=True),
            sub_total=Subquery(
                Issue.issue_objects.filter(parent=OuterRef("id"))
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            ),
            attachment_total=Subquery(
                FileAsset.objects.filter(
                    issue_id=OuterRef("id"), entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
                )
                .exclude(id__in=hidden_files)
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            ),
        )
    }
    many = _many(ids, plane_columns, locale)
    times = {"effort": effort.estimated(ids), "logged": effort.logged(ids)} if _TIMES & set(plane_columns) else {}
    states = second_names.read("state", {item.state_id for item in items.values() if item.state_id})
    values = item_values.read_for(user.id, set(ids)) if fields else {}
    shown = shown_values(fields, values, locale)
    rows = []
    for id in ids:
        item = items.get(id)
        if item is None:
            continue
        row = [f"{item.project.identifier}-{item.sequence_id}", item.name]
        if parents_from:
            parent = item.parent
            known = parent and parent.project_id in parents_from and parent.deleted_at is None
            row.append(f"{parent.project.identifier}-{parent.sequence_id}" if known else None)
        for column in plane_columns:
            if column in _TIMES:
                minutes = times[column].get(item.id)
                row.append(minutes and _number_or_text(round(minutes / 60, 2)))
            else:
                row.append(_plane_value(item, column, many, states, locale))
        for field in fields:
            row.append(shown(field, values.get(id, {}).get(str(field.id))))
        rows.append(row)
    return rows


def _many(ids, columns, locale):
    """{column: {issue ID: [names]}} for the columns that hold several values."""
    found = {}

    def gather(column, rows):
        each = found.setdefault(column, {})
        for issue_id, name in rows:
            each.setdefault(issue_id, []).append(name)

    if "assignee" in columns:
        gather(
            "assignee",
            IssueAssignee.objects.filter(issue_id__in=ids, assignee__isnull=False)
            .order_by("assignee__display_name")
            .values_list("issue_id", "assignee__display_name"),
        )
    if "labels" in columns:
        rows = list(
            IssueLabel.objects.filter(issue_id__in=ids, label__deleted_at__isnull=True)
            .order_by("label__sort_order", "label__name")
            .values_list("issue_id", "label_id", "label__name")
        )
        arabic = second_names.read("label", {label_id for _, label_id, _ in rows}) if locale == "ar" else {}
        gather("labels", [(issue_id, arabic.get(label_id) or name) for issue_id, label_id, name in rows])
    if "modules" in columns:
        gather(
            "modules",
            ModuleIssue.objects.filter(issue_id__in=ids, module__deleted_at__isnull=True)
            .order_by("module__name")
            .values_list("issue_id", "module__name"),
        )
    if "cycle" in columns:
        gather(
            "cycle",
            CycleIssue.objects.filter(issue_id__in=ids, cycle__deleted_at__isnull=True).values_list(
                "issue_id", "cycle__name"
            ),
        )
    return found


def _plane_value(item, column, many, states, locale):
    match column:
        case "state":
            return item.state and i18n.state_name(item.state.name, states.get(item.state_id), locale)
        case "priority":
            return _t(f"priority_{item.priority or 'none'}", locale)
        case "assignee" | "labels" | "modules" | "cycle":
            return JOIN.join(many.get(column, {}).get(item.id, [])) or None
        case "start_date":
            return item.start_date
        case "due_date":
            return item.target_date
        case "estimate":
            return item.estimate_point and _number_or_text(item.estimate_point.value)
        case "created_on":
            return item.created_at
        case "updated_on":
            return item.updated_at
        case "link":
            return item.link_total or 0
        case "attachment_count":
            return item.attachment_total or 0
        case "sub_issue_count":
            return item.sub_total or 0


def shown_values(fields, values, locale):
    """A function that turns a stored custom value into what the cell holds."""
    stored = [value for each in values.values() for value in each.values()]
    flat = [option for value in stored for option in (value if isinstance(value, list) else [value])]
    option_ids = {option for option in flat if isinstance(option, str)}
    with_options = [field.id for field in fields if field.type in ("dropdown", "labels")]
    options = {
        str(option.id): i18n.label(option.name_en, option.name_ar, locale)
        for option in FieldOption.objects.filter(field__in=with_options)
        if str(option.id) in option_ids
    }

    def ids_in(*types):
        of = {str(field.id) for field in fields if field.type in types}
        held = [value for each in values.values() for id, value in each.items() if id in of]
        return {one for value in held for one in (value if isinstance(value, list) else [value])}

    people = User.objects.filter(id__in=ids_in("person", "people")).values_list("id", "display_name")
    people = {str(id): name for id, name in people}

    def shown(field, value):
        if value is None:
            return None
        match field.type:
            case "number" | "money":
                return _number_or_text(value)
            case "rating":
                return value
            case "progress":
                return Percent(value)
            case "date":
                return date.fromisoformat(value)
            case "datetime":
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            case "checkbox":
                return _t("yes" if value else "no", locale)
            case "dropdown":
                return options.get(value)
            case "labels":
                return JOIN.join(name for option in value if (name := options.get(option))) or None
            case "person":
                return people.get(value)
            case "people":
                return JOIN.join(name for one in value if (name := people.get(one))) or None
            case "relation":
                return value.get("ref") or _t("private_item", locale)
            case "file" | "department":
                return value.get("name")
            case "files":
                return JOIN.join(file.get("name", "") for file in value)
        return value if isinstance(value, str | int | float) else str(value)

    return shown


class Percent(int):
    """A progress value, 0 to 100, written as a percentage."""


def _number_or_text(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return value
    return int(number) if number == number.to_integral_value() else float(number)


def org_zone():
    try:
        return ZoneInfo(OrgSettings.get().timezone or "UTC")
    except (KeyError, ValueError):
        return ZoneInfo("UTC")


def _local(moment, zone):
    """Excel has no time zones: a moment is written as the organization's clock shows it."""
    return moment.astimezone(zone).replace(tzinfo=None) if moment.tzinfo else moment


def as_text(cell, zone=None):
    if cell is None:
        return ""
    if isinstance(cell, Percent):
        return f"{int(cell)}%"
    if isinstance(cell, datetime):
        return _local(cell, zone or org_zone()).strftime("%Y-%m-%d %H:%M")
    if isinstance(cell, date):
        return cell.isoformat()
    return sanitize_csv_value(cell) if isinstance(cell, str) else cell


def _workbook(export):
    zone = org_zone()
    book = Workbook(write_only=True)
    sheet = book.create_sheet(export.sheet or _t("sheet_name", export.locale))
    sheet.sheet_view.rightToLeft = export.locale == "ar"
    sheet.freeze_panes = "A2"
    for index in range(len(export.headers)):
        letter = get_column_letter(index + 1)
        seen = [str(as_text(row[index], zone)) for row in export.rows[:MEASURED_ROWS]]
        longest = max([len(str(export.headers[index]))] + [len(text) for text in seen])
        sheet.column_dimensions[letter].width = max(NARROWEST, min(WIDEST, longest + 2))
    last = get_column_letter(len(export.headers))
    sheet.auto_filter.ref = f"A1:{last}{len(export.rows) + 1}"

    bold = Font(bold=True)
    header = []
    for title in export.headers:
        cell = WriteOnlyCell(sheet, value=sanitize_csv_value(title))
        cell.font = bold
        header.append(cell)
    sheet.append(header)
    for row in export.rows:
        sheet.append([_cell(sheet, value, zone) for value in row])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _cell(sheet, value, zone):
    if isinstance(value, Percent):
        cell = WriteOnlyCell(sheet, value=int(value) / 100)
        cell.number_format = "0%"
        return cell
    if isinstance(value, datetime):
        cell = WriteOnlyCell(sheet, value=_local(value, zone))
        cell.number_format = "yyyy-mm-dd hh:mm"
        return cell
    if isinstance(value, date):
        cell = WriteOnlyCell(sheet, value=value)
        cell.number_format = "yyyy-mm-dd"
        return cell
    if isinstance(value, str):
        return sanitize_csv_value(value)
    return value


def _t(name, locale):
    return i18n.t(f"exports.{name}", locale)
