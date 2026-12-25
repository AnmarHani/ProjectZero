# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Tasks, requests and people as later steps read them, and only as far as the author of the flow may read them."""

from collections import defaultdict

from projectzero.auto.events import project_items
from projectzero.auto.flow import scope, values
from projectzero.auto.flow_models import Step
from projectzero.auto.registry import Bad
from projectzero.core import i18n
from projectzero.items import field_access, item_values, second_names, status_sets
from projectzero.org import access, automation_account
from projectzero.org.models import Department
from projectzero.org.workspace import the_workspace
from plane.db.models import IssueAssignee, IssueLabel, User
from plane.utils.host import base_host

# `projectzero.req` has `read(user, ids)`, `recent(user, place, params)` and `asker(id)`. This app may not import it.
_requests = None


def register_requests(read, recent, asker):
    global _requests
    _requests = read, recent, asker


def requests(user, ids):
    """As `tasks`, with the answers of the form."""
    return _requests[0](user, ids)


def recent_requests(user, place, params):
    return _requests[1](user, place, params)


def asker(id):
    """Who has asked for a request. If an automation sent it for nobody, that is the person who looks after it."""
    return _requests[2](id)


def person(user):
    if not user:
        return user
    email = "" if user.is_bot else user.email
    return {"id": str(user.id), "name": automation_account.called(user), "email": email}


def address(path):
    return f"{base_host(None, is_app=True)}/{the_workspace().slug}/{path}"


def tasks(user, ids, *, whole=False):
    """Those of the tasks that the person may open through a role, in the order of the IDs. `whole` adds the text."""
    ids = list(ids)
    rows = (
        project_items()
        .filter(id__in=ids, project__in=access.readable(user.id)[0])
        .select_related("project", "state__pz_status__status", "parent__project", "created_by")
    )
    rows = {row.id: row for row in (rows if whole else rows.defer("description_html", "description_stripped"))}
    if not rows:
        return []
    locale, slug_of = i18n.locale_of(user), address("browse/")
    states = second_names.read("state", {row.state_id for row in rows.values()})
    assignees, labels = defaultdict(list), defaultdict(list)
    for each in IssueAssignee.objects.filter(issue__in=rows).select_related("assignee").order_by("created_at", "id"):
        assignees[each.issue_id].append(person(each.assignee))
    links = list(IssueLabel.objects.filter(issue__in=rows).select_related("label").order_by("created_at", "id"))
    names = second_names.read("label", {each.label_id for each in links})
    for each in links:
        labels[each.issue_id].append(i18n.label(each.label.name, names.get(each.label_id), locale))
    custom = _fields(user, rows)
    found = []
    for id in ids:
        if not (row := rows.get(id)):
            continue
        code = _code(row)
        parent = row.parent if row.parent_id and row.parent.project_id == row.project_id else None
        task = {
            "id": str(row.id),
            "code": code,
            "title": row.name,
            "url": f"{slug_of}{code}/",
            "project": {"id": str(row.project_id), "name": row.project.name},
            "status": row.state
            and {
                "id": str(row.state_id),
                "name": i18n.state_name(row.state.name, states.get(row.state_id), locale),
                "group": status_sets.group(row.state),
            },
            "priority": row.priority,
            "start_date": row.start_date and row.start_date.isoformat(),
            "due_date": row.target_date and row.target_date.isoformat(),
            "assignees": assignees[row.id],
            "creator": person(row.created_by),
            "labels": labels[row.id],
            "parent": parent and {"id": str(parent.id), "code": _code(parent), "title": parent.name},
            "fields": custom.get(row.id, {}),
        }
        if whole:
            task["text"] = row.description_stripped or ""
        found.append(task)
    return found


def task(user, id):
    return next(iter(tasks(user, [id], whole=True)), None)


def _code(row):
    return f"{row.project.identifier}-{row.sequence_id}"


def _fields(user, rows):
    visible = {}
    for project_id in {row.project_id for row in rows.values()}:
        visible |= field_access.visible_fields(user.id, {"project": project_id})
    return named(item_values.read_for(user.id, list(rows)), visible, i18n.locale_of(user))


def named(found, visible, locale):
    """Custom values as a person reads them: options and people with their names, numbers as numbers."""
    options = {
        str(option.id): i18n.label(option.name_en, option.name_ar, locale)
        for field in visible.values()
        for option in field.options.all()
    }
    holders = {
        str(value)
        for each in found.values()
        for id, value in each.items()
        if id in visible and visible[id].type in ("person", "people")
        for value in (value if isinstance(value, list) else [value])
    }
    people = {str(user.id): person(user) for user in User.objects.filter(id__in=holders)}
    departments = {}
    if any(field.type == "department" for field in visible.values()):
        departments = {str(one.id): one.label for one in Department.objects.labelled(locale)}

    def read(field, value):
        match field.type:
            case "dropdown":
                return options.get(str(value))
            case "labels":
                return [options[str(each)] for each in value if str(each) in options]
            case "person":
                return people.get(str(value))
            case "people":
                return [people[str(each)] for each in value if str(each) in people]
            case "department":
                return departments.get(str(value))
            case "number" | "rating" | "progress":
                number = values.number(value)
                return value if number is None else values.plain(number)
        return value

    return {
        item: {str(id): read(visible[str(id)], value) for id, value in each.items() if str(id) in visible}
        for item, each in found.items()
    }


def target(ctx, value):
    """The row of the task that a setting names: one within reach of the flow, or one that this very run made."""
    if value in (None, ""):
        raise Bad("no_item")
    issue = project_items().select_related("project").filter(id=task_id(ctx.author, value)).first()
    if issue and (issue.project_id in scope.projects(ctx.author.id, ctx.place) or made_here(ctx, "task", issue.id)):
        return issue
    raise Bad("target_gone")


def made_here(ctx, noun, id):
    """Whether this very run made the task or the request. Only steps that made it themselves say so: one that is off
    passes on whatever came before it."""
    nodes = ctx.run.version.graph["nodes"]
    makers = [node["id"] for node in nodes if node["kind"] == f"{noun}_create" and not node["off"]]
    rows = Step.objects.filter(run=ctx.run, node__in=makers, status=Step.Status.DONE)
    return rows.filter(**{f"output__{noun}__id": str(id)}).exists()


def task_id(user, value):
    """The ID of the task that a setting names by its ID or its number, or None."""
    if id := scope.uuid_of(value):
        return id
    code, _, number = str(value).rpartition("-")
    if not code or not number.isdecimal():
        return None
    rows = project_items().filter(project__identifier__iexact=code, sequence_id=int(number))
    return rows.filter(project__in=access.readable(user.id)[0]).values_list("id", flat=True).first()
