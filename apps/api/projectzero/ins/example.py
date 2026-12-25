# SPDX-License-Identifier: AGPL-3.0-only

"""One example for a new organization: a project with tasks, a request and a dashboard. All of it says "Example" in its
name, and all of it goes with one press.

What was made is kept by ID beside the progress of the setup guide, so nothing else can be taken out by mistake.
"""

from datetime import timedelta

from crum import impersonate

from projectzero.core import audit, i18n, zones
from projectzero.core.errors import Conflict
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.ins import starters
from projectzero.ins.dashboard_models import Dashboard
from projectzero.items.plane_create import after_create, create_item
from projectzero.org import access, changes, projects, setup_guide
from projectzero.org.workspace import the_workspace
from projectzero.req import types
from projectzero.req.service import drafts, example, submit
from plane.db.models import Project, State

CODE = "EXAMPLE"
# Key of the text, group of the state, priority, first and last day counted from today.
TASKS = (
    ("choose", "completed", "medium", -12, -8),
    ("plan", "completed", "high", -8, -3),
    ("furniture", "started", "high", -2, 4),
    ("network", "started", "urgent", 0, 2),
    ("signs", "unstarted", "low", 3, 8),
    ("tell", "unstarted", "medium", 5, 6),
    ("move", "unstarted", "high", 9, 10),
    ("party", "backlog", "none", None, None),
)

audit.register_action("example.created", "organization")
audit.register_action("example.removed", "organization")


def shown(user_id):
    """Where to find what this person may open of it, or None while there is no example."""
    made = setup_guide.saved().get("example")
    if made is None:
        return None
    can_open = access.can(user_id, PROJECT_READ, {PROJECT: made["project"]})
    is_there = can_open and Project.objects.filter(id=made["project"]).exists()
    return {
        "project": made["project"] if is_there else None,
        "request": example.number_for(user_id, made["request"]),
        "dashboard": made["dashboard"]
        if Dashboard.objects.filter(id=made["dashboard"], owner=user_id).exists()
        else None,
    }


def create(user):
    locale = i18n.locale_of(user)
    with setup_guide.change() as saved, impersonate(user):
        if "example" in saved:
            raise Conflict("example_exists", message_key="setup.example_exists")
        project = _project(user, locale)
        request = _request(user, locale)
        saved["example"] = {
            "project": str(project.id),
            "request": request and str(request.pk),
            "dashboard": str(_dashboard(user, project, locale).id),
        }
        audit.record("example.created", actor=user, target_id=the_workspace().id)


def remove(user):
    """Everything, also what people have added to the project since."""
    with setup_guide.change() as saved:
        made = saved.pop("example", None)
        if made is None:
            return
        # What was looked at stays done.
        saved.setdefault("steps", {})["example"] = setup_guide.DONE
        Dashboard.objects.filter(id=made["dashboard"]).delete()
        with changes.automatic():
            example.remove(made["request"])
            for project in Project.all_objects.filter(id=made["project"]):
                project.delete(soft=False)
        audit.record("example.removed", actor=user, target_id=the_workspace().id)


def _t(key, locale):
    return i18n.t(f"example.{key}", locale)


def _project(user, locale):
    workspace = the_workspace()
    data = {
        "name": _t("project", locale),
        "identifier": CODE,
        "description": _t("project_about", locale),
        "logo_props": {"in_use": "icon", "icon": {"name": "rocket", "color": "#0b6b6b"}},
        "project_lead": str(user.id),
    }
    with changes.change(user) as ch:
        project = projects.create(ch, workspace, data, kind="project")
    states = {state.group: state for state in State.objects.filter(project=project).order_by("-sequence")}
    today, made = zones.today(user), []
    for key, group, priority, first, last in TASKS:
        row = {
            "name": _t(f"task.{key}", locale),
            "state_id": str(states[group].id),
            "priority": priority,
            "assignee_ids": [str(user.id)] if group == "started" else [],
            "start_date": None if first is None else str(today + timedelta(days=first)),
            "target_date": None if last is None else str(today + timedelta(days=last)),
        }
        made.append((create_item(project, row), row))
    after_create(made, workspace.slug, notify=False)
    return project


def _request(user, locale):
    """Sent to a type that takes requests already, or None where there is none yet."""
    type = types.submittable_by(user.id).order_by("created_at").first()
    if type is None:
        return None
    answers = {
        question["field_id"]: _answer(question, user, locale)
        for question in types.questions_of(types.definition(type))
        if question["required"]
    }
    draft = drafts.create_draft(user, type.id, _t("request", locale), answers)
    return submit(user, draft.pk)


def _answer(question, user, locale):
    match question["type"]:
        case "date":
            return str(zones.today(user) + timedelta(days=7))
        case "dropdown":
            return question["options"][0]["id"]
        case "number":
            return 1
        case "checkbox":
            return True
        case _:
            return _t("answer", locale)


def _dashboard(user, project, locale):
    dashboard = Dashboard.objects.create(
        owner=user, **{f"name_{locale}": _t("dashboard", locale)}, filters={"project_id__in": str(project.id)}
    )
    starters.add(dashboard, "work_items", locale)
    return dashboard
