# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from functools import partial
from types import SimpleNamespace

from crum import impersonate
from django.utils import timezone

from orgdesk.core import audit
from orgdesk.ins.dashboard_models import Dashboard
from orgdesk.items import meetings, second_names, values
from orgdesk.items.field_models import Field, FieldRole
from orgdesk.items.meeting_models import Meeting
from orgdesk.proj.time_models import TimeEntry, TimeLock
from orgdesk.items.personal_models import PersonalTask
from orgdesk.items.sticky_pin_models import StickyPin
from orgdesk.org import audience, changes, departments, placement, projector, roles
from orgdesk.org.models import (
    Department,
    DepartmentHome,
    DepartmentLink,
    DepartmentMember,
    DepartmentPin,
    Folder,
    Invitation,
    ProjectPlace,
    Role,
    Team,
    TeamJoin,
    TeamMember,
)
from orgdesk.proj.template_models import (
    Schedule,
    MadeFrom,
    Template,
    TemplateInstance,
    TemplatePlace,
    TemplateRun,
    TemplateVersion,
)
from orgdesk.req import queues, service, types
from orgdesk.req.models import Assignment
from orgdesk.req.service import comments, lifecycle
from orgdesk.tests.give import give
from plane.db import models as plane
from plane.license.models import Instance

SLUG = "northwind"
AUTHORS = {"a": "member", "b": "member_of_another_project"}
ICON = {"in_use": "emoji", "emoji": {"value": "128187"}}


@dataclass
class Canary:
    """Two private projects and the queue of a department, with the same content, and two request types of the
    department with four requests. Every text in them is a marker that appears nowhere else."""

    workspace: plane.Workspace
    people: dict = field(default_factory=dict)
    # marker -> who may see it, as a key of `allow.ALLOW`
    markers: dict = field(default_factory=dict)
    # marker -> the field that holds it, for the message of a failed test
    fields: dict = field(default_factory=dict)
    # "a", "b", and "q" for the queue -> name of an ID in `calls.py` -> ID
    ids: dict = field(default_factory=dict)
    project_a: plane.Project = None
    project_b: plane.Project = None
    item_a: plane.Issue = None
    item_b: plane.Issue = None
    department: Department = None

    def mark(self, key, name):
        marker = f"CANARY-{uuid.uuid4().hex}"
        self.markers[marker] = key
        self.fields[marker] = f"{key}: {name}"
        return marker


def employee(canary, name):
    """A person with an account and no project. Their own name is not a secret inside the organization."""
    user = plane.User.objects.create(
        email=f"{name}@example.com", username=uuid.uuid4().hex, first_name=name, display_name=name
    )
    plane.Profile.objects.create(user=user, language="en", is_onboarded=True)
    projector.project([user.id])
    plane.WorkspaceUserProperties.objects.create(workspace=canary.workspace, user=user)
    canary.people[name] = user
    return user


def build_canary():
    owner = plane.User.objects.create(email="owner@example.com", username=uuid.uuid4().hex, display_name="owner")
    Instance.objects.create(
        instance_name="x", instance_id="x", current_version="1", last_checked_at=timezone.now(), is_setup_done=True
    )
    canary = Canary(plane.Workspace.objects.create(name="Northwind", slug=SLUG, owner=owner))
    for side, name in AUTHORS.items():
        author = employee(canary, name)
        with impersonate(author):  # Plane writes the signed-in person into each row
            canary.ids[side], item = _project(canary, side, author)
        setattr(canary, f"project_{side}", item.project)
        setattr(canary, f"item_{side}", item)
    _relation(canary, "b", "a", "blocked_by", "blocking")
    _relation(canary, "a", "b", "relates_to", "relates_to")
    _meeting(canary)
    _time(canary)
    canary.ids["q"] = _queue(canary, owner)
    dashboards = _dashboards(canary)
    templates = _templates(canary)
    template_run = _template_run(canary, templates[0])
    template_schedule = _template_schedule(canary, templates[0])
    request_type = _request_type(canary)
    sent, draft, of_resolver = _requests(canary, request_type)
    waiting = _waiting(canary)
    open_field, limited_field, limited_file = _fields(canary)
    assignments = [
        str(Assignment.objects.of(waiting).get(approver=canary.people[name]).pk)
        for name in ("approver", "approver_of_later_step")
    ]
    for ids in canary.ids.values():  # There is only one department with requests, and everybody asks for them.
        ids.field, ids.limited_field, ids.limited_file = str(open_field.id), str(limited_field.id), str(limited_file.id)
        ids.request_type, ids.request, ids.request_draft = (str(row.pk) for row in (request_type, sent, draft))
        ids.request_number, ids.request_draft_number = (queues.number(row.issue) for row in (sent, draft))
        ids.request_waiting, ids.request_waiting_number = str(waiting.pk), queues.number(waiting.issue)
        ids.request_by_resolver, ids.request_by_resolver_number = str(of_resolver.pk), queues.number(of_resolver.issue)
        ids.type_with_steps = str(waiting.type_id)
        ids.item_number = f"{ids.identifier}-{ids.number}"
        ids.assignment, ids.later_assignment = assignments
        (ids.dashboard, ids.card), (ids.dashboard_shared, ids.card_shared) = dashboards
        ids.template, ids.template_shared, ids.template_in_project = templates
        ids.template_version = "1"
        ids.template_run = template_run
        ids.template_schedule = template_schedule
    return canary


def _relation(canary, side, other, kind, inverse):
    """A relation that the author of one project made to the item of the other. Plane writes it into the history of both
    items, each time under the project where it was made, with the number of the item at the other end."""
    item, related = getattr(canary, f"item_{side}"), getattr(canary, f"item_{other}")
    inside, author = {"project": item.project}, canary.people[AUTHORS[side]]
    with impersonate(author):
        plane.IssueRelation.objects.create(issue=item, related_issue=related, relation_type=kind, **inside)
        for issue, named, key, field in ((item, related, other, kind), (related, item, side, inverse)):
            plane.IssueActivity.objects.create(
                issue=issue,
                actor=author,
                verb="updated",
                field=field,
                old_value="",
                new_value=canary.mark(f"item_{key}", f"number, in the history of a related item ({field})"),
                old_identifier=named.id,
                epoch=1,
                **inside,
            )


def _dashboards(canary):
    """Two of the author of project A, one private and one shared to view with team A and with a team that the author of
    project B is in. Its viewers must not learn who else it is shared with. Returns the IDs of each and of a card."""
    author = canary.people["member"]
    with changes.automatic():
        readers = Team.objects.create(name_en="Readers of a dashboard")
        TeamMember.objects.create(team=readers, user=canary.people["member_of_another_project"])
        teams = audience.make([{"kind": "team", "id": team} for team in (readers.id, canary.ids["a"].team)])
    made = []
    for key, view_audience in (("dashboard_private", None), ("dashboard_shared", teams)):
        dashboard = Dashboard.objects.create(
            owner=author, name_en=canary.mark(key, "name"), view_audience=view_audience
        )
        card = dashboard.cards.create(
            kind="number",
            title=canary.mark(key, "widget title"),
            spec={"source": "work_items", "measures": [{"fn": "count"}]},
            layout={"x": 0, "y": 0, "w": 3, "h": 2},
        )
        dashboard.cards.create(
            kind="text", spec={"text": canary.mark(key, "text widget")}, layout={"x": 3, "y": 0, "w": 3, "h": 2}
        )
        made.append((str(dashboard.id), str(card.id)))
    return made


def _templates(canary):
    """Three of the author of project A: a private one, one shared with team A and with a team that the author of
    project B is in, and one shared with project A. Its readers must not learn who else has one, and only who may change
    one reads its draft. Returns their IDs."""
    author = canary.people["member"]
    with changes.automatic():
        readers = Team.objects.create(name_en="Readers of a template")
        TeamMember.objects.create(team=readers, user=canary.people["member_of_another_project"])
        teams = audience.make([{"kind": "team", "id": team} for team in (readers.id, canary.ids["a"].team)])

    def payload(key, what):
        mark = partial(canary.mark, key)
        item = {"n": 1, "title": mark(f"{what} work item"), "description_html": mark(f"{what} description")}
        variable = {"key": "who", "type": "text", "name": {"en": mark(f"{what} variable"), "ar": ""}}
        empty = {"links": [], "cycles": [], "modules": [], "project": None}
        return {"format": 1, "kind": "work_item", "variables": [variable], "items": [item], **empty}

    made = []
    for key, readers_of_it, project in (
        ("template_private", None, None),
        ("template_shared", teams, None),
        ("template_in_project", None, canary.project_a),
    ):
        template = Template.objects.create(
            kind="work_item",
            owner=author,
            name_en=canary.mark(key, "name"),
            description_en=canary.mark(key, "description"),
            audience=readers_of_it,
            draft=payload(f"{key}_draft", "draft"),
        )
        template.current_version = TemplateVersion.objects.create(
            template=template, number=1, format=1, payload=payload(key, "published"), published_by=author
        )
        template.save()
        if project:
            TemplatePlace.objects.create(template=template, place_type="project", project=project)
        made.append(str(template.id))
    return made


def _template_run(canary, template_id):
    """A run of the author of project A, with what was typed for its row and the row's label. It is theirs alone."""
    author = canary.people["member"]
    with changes.automatic():
        run = TemplateRun.objects.create(
            template_id=template_id,
            template_name_en=canary.mark("template_run", "template name"),
            kind="work_item",
            created_by=author,
            project=canary.project_a,
            state=TemplateRun.State.FAILED,
            total=1,
            failed=1,
        )
        TemplateInstance.objects.create(
            run=run,
            position=0,
            start_on=date(2027, 1, 4),
            values={"who": canary.mark("template_run", "value")},
            label=canary.mark("template_run", "row label"),
            state=TemplateInstance.State.FAILED,
            error={"code": "creator_cannot", "at": "", "message": canary.mark("template_run", "error")},
        )
        # The item of project A was made from the private template: its readers learn that, and only its author which.
        MadeFrom.objects.create(
            issue=canary.item_a,
            template_id=template_id,
            template_name_en=canary.mark("made_from", "template name"),
            version_number=1,
            made_by=author,
            top=True,
        )
    return str(run.id)


def _template_schedule(canary, template_id):
    """A schedule of the author of project A for their private template, with a value that has a marker. Its owner and
    the project's managers see it; only who may see the template learns its name, kept in the schedule as a copy that
    shows only once the template is gone, so the copy is the template's own name with its marker."""
    with changes.automatic():
        schedule = Schedule.objects.create(
            template_id=template_id,
            template_name_en=Template.objects.get(pk=template_id).name_en,
            owner=canary.people["member"],
            project=canary.project_a,
            repeat={"unit": "week", "every": 1, "days": [0]},
            values={"who": {"value": canary.mark("template_schedule", "value")}},
            next_start_on=date(2027, 1, 4),
            next_run_at=datetime(2027, 1, 4, tzinfo=UTC),
        )
    return str(schedule.id)


def _fields(canary):
    """Two fields of project A with a value on its item, one of them only for managers, one of the department, and one
    of project B, through which the item of B names that of A. A File field of project A, also only for managers, holds
    an attachment of the item, which its history names as Plane does (FR-08.3). Returns the first two and the file."""

    def field(key, type="text", **place):
        [scope_type] = place
        texts = {
            name: canary.mark(key, f"custom field, {name}") for name in ("name_en", "name_ar", "help_en", "help_ar")
        }
        return Field.objects.create(scope_type=scope_type, type=type, **place, **texts)

    def fill(item, field, raw):
        question = {"field_id": str(field.id), "type": field.type, "required": False}
        values.set(item.id, {question["field_id"]: raw}, [question], check_required=False)

    open_field, limited = (field(key, project=canary.project_a) for key in ("field_open", "field_limited"))
    FieldRole.objects.create(field=limited, role=roles.builtin("project_manager"), can_view=True)
    fill(canary.item_a, open_field, canary.mark("field_open", "custom field, value"))
    fill(canary.item_a, limited, canary.mark("field_limited", "custom field, value"))
    fill(canary.item_b, field("item_b", "relation", project=canary.project_b), str(canary.item_a.id))
    field("field_department", department=canary.department)

    holder = field("field_limited", "file", project=canary.project_a)
    FieldRole.objects.create(field=holder, role=roles.builtin("project_manager"), can_view=True)
    item, inside = canary.item_a, {"workspace": canary.workspace, "project": canary.project_a}
    file = plane.FileAsset.objects.create(
        issue=item,
        entity_type="ISSUE_ATTACHMENT",
        attributes={"name": canary.mark("field_limited", "file name"), "type": "text/plain", "size": 1},
        asset=f"{canary.workspace.id}/{canary.mark('field_limited', 'file address')}",
        is_uploaded=True,
        **inside,
    )
    plane.IssueActivity.objects.create(
        issue=item,
        actor=canary.people[AUTHORS["a"]],
        verb="created",
        field="attachment",
        new_value=canary.mark("field_limited", "file, in the history"),
        new_identifier=file.id,
        epoch=1,
        **inside,
    )
    fill(item, holder, str(file.id))
    return open_field, limited, file


def _meeting(canary):
    """The item of project A is a Meeting that was cancelled."""

    def text(name):
        return canary.mark("item_a", name)

    item, now = canary.item_a, timezone.now()
    plane.Issue.objects.filter(pk=item.pk).update(type=meetings.meeting_type().issue_type)
    person = {
        "kind": "invitee",
        "name": text("meeting_person, name"),
        "email": f"{text('meeting_person, address')}@example.org",
        "user_id": None,
        "answers": [{"question": "Topic", "answer": text("meeting_person, answer")}],
    }
    Meeting.objects.create(
        issue=item,
        starts_at=now,
        ends_at=now + timedelta(hours=1),
        place_kind="online",
        place=text("meeting_place"),
        join_url=f"https://example.com/{text('meeting_link')}",
        hosts=[{"name": text("meeting_person, host"), "user_id": None}],
        people=[person],
        cancelled_at=now,
        cancelled_by="invitee",
        cancel_reason=text("meeting_reason"),
    )


def _queue(canary, owner):
    """The queue of a department, holding all that a project can hold. Plane shows it to nobody, not even to the manager
    of the department, who is the author of everything in it and has a grant that names it."""
    with changes.change(owner, "canary") as ch:
        canary.department = departments.create(ch, code="CQ", name_en="Canary desk")
    canary.department.refresh_from_db()
    queue, manager = canary.department.queue_project, employee(canary, "department_manager")
    give(manager, "department_manager", {"department": canary.department.id})
    with impersonate(manager):
        content = _content(canary, "q", queue, manager)
    ids = {
        "project": queue,
        "person": manager,
        "department": canary.department,
        "grant": give(manager, "project_manager", {"project": queue.id}),
        **content,
    }
    ids = {name: str(row.id) for name, row in ids.items()}
    names = {
        "identifier": queue.identifier,
        "number": str(content["issue"].sequence_id),
        "membership": str(uuid.uuid4()),
    }
    # The rest is in no project, so that of project A does.
    return SimpleNamespace(**{**vars(canary.ids["a"]), **ids, **names})


def _request_type(canary):
    """One that `requester` and `resolver` may send, with a question in its draft that is not published yet. It is in a
    folder of the department."""

    def both(key, name):
        return {"en": canary.mark(key, name), "ar": canary.mark(key, f"{name}, Arabic")}

    def question(key, name, type="dropdown"):
        options = [f"{name}, option"] if type == "dropdown" else []
        return {
            "key": name,
            "field_id": None,
            "type": type,
            "label": both(key, name),
            "help": both(key, f"{name}, help"),
            "required": True,
            "options": [{"key": each, "id": None, "label": both(key, each)} for each in options],
        }

    def section(key, name, *questions):
        return {"key": name, "title": both(key, name), "questions": list(questions)}

    manager, requester, resolver = (
        canary.people["department_manager"],
        employee(canary, "requester"),
        employee(canary, "resolver"),
    )
    give(resolver, "resolver", {"department": canary.department.id})
    form = section(
        "type_published",
        "section",
        question("type_published", "question"),
        question("type_published", "short question", "text"),
        question("type_published", "long question", "long_text"),
    )
    with changes.change(manager, "canary") as ch:
        names = {name: canary.mark("folder_q", f"folder, {name}") for name in ("name_en", "name_ar")}
        folder = placement.create_folder(ch, canary.department.id, **names)
        canary.ids["q"].place_folder = str(folder.id)
        type = types.create(ch, canary.department, both("type_published", "request type"), ICON, folder)
        types.save_draft(ch, type, {"form": {"sections": [form]}, "chain": {"steps": []}})
        requesters = [{"kind": "person", "id": user.id} for user in (requester, resolver)]
        types.set_people(ch, type, requesters=requesters, resolvers=requesters[1:])
        types.publish(ch, type)
        new = section("type_draft", "new section", question("type_draft", "new question"))
        types.save_draft(ch, type, {**type.draft, "form": {"sections": [*type.draft["form"]["sections"], new]}})
    return type


def _requests(canary, type):
    """One that `requester` sent and `resolver` took, with a comment and a private note. One that `requester` is still
    writing. And one that `resolver` sent, with a note that is not for them, although they resolve this type."""
    requester, resolver, manager = (canary.people[name] for name in ("requester", "resolver", "department_manager"))
    choice, short, long = types.questions_of(types.definition(type))

    def write(key, person):
        answers = {
            choice["field_id"]: choice["options"][0]["id"],
            short["field_id"]: canary.mark(key, "short answer"),
            long["field_id"]: canary.mark(key, "long answer"),
        }
        return service.create_draft(person, type.id, canary.mark(key, "title"), answers)

    sent = service.submit(requester, write("request_open", requester).pk)
    lifecycle.take(resolver, sent.pk)
    _comment(canary, sent, requester, "request_open", private=False)
    _comment(canary, sent, resolver, "private_note", private=True)
    of_resolver = service.submit(resolver, write("request_by_resolver", resolver).pk)
    _comment(canary, of_resolver, manager, "note_on_request_by_resolver", private=True)
    return sent, write("request_draft", requester), of_resolver


def _comment(canary, request, author, key, private):
    text = canary.mark(key, "private note" if private else "comment")
    comments.add(author, request.pk, f"<p>{text}</p>", private)


def _waiting(canary):
    """One that `requester` sent under a type with two approval steps. It waits for `approver`, who decides first.
    Nobody has told `approver_of_later_step` of it. `manager_who_approves` decides at that step too, and may open it as
    a manager of the department, without the private note on it."""

    def text(name):
        return {"en": canary.mark("request_waiting", name), "ar": ""}

    def step(name, *approvers):
        people = [person(employee(canary, approver)) for approver in approvers]
        return {"key": name, "name": text(name), "rule": "all", "approvers": people}

    def person(user):
        return {"kind": "person", "id": str(user.id)}

    requester = canary.people["requester"]
    question = {
        "key": "q",
        "field_id": None,
        "type": "text",
        "label": text("question"),
        "help": {"en": "", "ar": ""},
        "required": True,
        "options": [],
    }
    section = {"key": "s", "title": text("section"), "questions": [question]}
    steps = [step("first step", "approver"), step("second step", "approver_of_later_step", "manager_who_approves")]
    give(canary.people["manager_who_approves"], "department_manager", {"department": canary.department.id})
    manager = canary.people["department_manager"]
    with changes.change(manager, "canary") as ch:
        name = {"en": canary.mark("type_with_steps", "request type with steps"), "ar": ""}
        type = types.create(ch, canary.department, name, ICON)
        types.save_draft(ch, type, {"form": {"sections": [section]}, "chain": {"steps": steps}})
        types.set_people(ch, type, requesters=[person(requester)], resolvers=[person(canary.people["resolver"])])
        types.publish(ch, type)
    [question] = types.questions_of(types.definition(type))
    answers = {question["field_id"]: canary.mark("request_waiting", "answer")}
    draft = service.create_draft(requester, type.id, canary.mark("request_waiting", "title"), answers)
    sent = service.submit(requester, draft.pk)
    _comment(canary, sent, manager, "note_on_request_waiting", private=True)
    return sent


def _time(canary):
    """Time tracking is on in both projects, an earlier month is locked, and each item has time with a note."""
    today = timezone.now().date()
    for side, name in AUTHORS.items():
        project, item = getattr(canary, f"project_{side}"), getattr(canary, f"item_{side}")
        plane.Project.objects.filter(pk=project.pk).update(is_time_tracking_enabled=True)
        TimeLock.objects.create(project=project, locked_until=today - timedelta(days=30))
        entry = TimeEntry.objects.create(
            issue=item,
            user=canary.people[name],
            entry_date=today,
            minutes=30,
            note=canary.mark(f"item_{side}", "time note"),
        )
        canary.ids[side].time_entry = str(entry.id)


def _project(canary, side, author):
    """A project with its content, and what its author has besides. Returns the IDs and one item."""
    workspace = canary.workspace
    project = plane.Project.objects.create(
        name=canary.mark(f"item_{side}", "project name"),
        identifier=f"CAN{side.upper()}",
        workspace=workspace,
        network=0,
        guest_view_all_features=True,
        cycle_view=True,
        module_view=True,
        issue_views_view=True,
        intake_view=True,
    )
    plane.ProjectIdentifier.objects.create(name=project.identifier, project=project, workspace=workspace)
    give(author, "member", {"project": project.id})
    content = _content(canary, side, project, author)
    ids = {
        "project": project,
        "membership": plane.ProjectMember.objects.get(project=project, member=author),
        "person": author,
        **content,
        **_own(canary, side, project, author, content),
    }
    names = {"identifier": project.identifier, "number": str(content["issue"].sequence_id)}
    return SimpleNamespace(**{name: str(row.id) for name, row in ids.items()}, **names), content["issue"]


def _content(canary, side, project, author):
    """One item and everything that belongs to it or to its project, by the name of its ID."""

    def text(name):
        return canary.mark(f"item_{side}", name)

    workspace, now = canary.workspace, timezone.now()
    inside = {"project": project}
    anywhere = {"workspace": workspace}
    estimate = plane.Estimate.objects.create(name=text("estimate"), **inside)
    point = plane.EstimatePoint.objects.create(estimate=estimate, value=text("estimate point")[:255], **inside)
    project.estimate, project.description = estimate, text("project description")
    project.save()
    state = plane.State.objects.create(name=text("state"), default=True, group="started", **inside)
    triage = plane.State.objects.create(name=text("intake state"), group="triage", is_triage=True, **inside)
    label = plane.Label.objects.create(name=text("label"), workspace=workspace, **inside)

    for thing, name in ((state, "state"), (triage, "intake state"), (label, "label")):
        second_names.put(thing, text(f"{name}, Arabic name"))

    def item(name, **kw):
        return plane.Issue.objects.create(
            name=text(name),
            description_html=f"<p>{text(f'{name}, description')}</p>",
            **{"state": state, **inside, **kw},
        )

    issue = item("item", priority="high", estimate_point=point, target_date=now.date())
    plane.IssueAssignee.objects.create(issue=issue, assignee=author, **inside)
    plane.IssueLabel.objects.create(issue=issue, label=label, **inside)
    plane.IssueSubscriber.objects.create(issue=issue, subscriber=author, **inside)
    item("sub-item", parent=issue)
    archived = item("archived item", archived_at=now.date())
    waiting = item("intake item", state=triage)
    intake = plane.Intake.objects.create(name="Intake", is_default=True, **inside)
    plane.IntakeIssue.objects.create(intake=intake, issue=waiting, **inside)

    comment = plane.IssueComment.objects.create(
        issue=issue, actor=author, comment_html=f"<p>{text('comment')}</p>", **inside
    )
    plane.CommentReaction.objects.create(comment=comment, actor=author, reaction="128077", **inside)
    plane.IssueReaction.objects.create(issue=issue, actor=author, reaction="128077", **inside)
    plane.IssueLink.objects.create(
        issue=issue, title=text("link title"), url=f"https://example.com/{text('link address')}", **inside
    )
    plane.IssueActivity.objects.create(
        issue=issue, actor=author, verb="updated", field="name", old_value=text("history"), epoch=1, **inside
    )
    audit.record(
        "work_item.deleted",
        actor=author,
        target_id=issue.id,
        target_ref=f"{project.identifier}-{issue.sequence_id}",
        project_id=project.id,
        reason=text("reason in the audit log"),
    )
    file = plane.FileAsset.objects.create(
        workspace=workspace,
        issue=issue,
        entity_type="ISSUE_ATTACHMENT",
        attributes={"name": text("file name"), "type": "text/plain", "size": 1},
        asset=f"{workspace.id}/{text('file address')}",
        is_uploaded=True,
        **inside,
    )

    def version(of):
        return plane.IssueDescriptionVersion.objects.create(
            issue=of, owned_by=author, description_html=f"<p>{text('earlier description')}</p>", **inside
        )

    week = {"start_date": now - timedelta(days=1), "end_date": now + timedelta(days=6), "owned_by": author}
    cycle = plane.Cycle.objects.create(name=text("cycle"), description=text("cycle description"), **week, **inside)
    plane.CycleIssue.objects.create(cycle=cycle, issue=issue, **inside)
    plane.CycleUserProperties.objects.create(cycle=cycle, user=author, **inside)
    old_cycle = plane.Cycle.objects.create(name=text("archived cycle"), archived_at=now, **week, **inside)
    module = plane.Module.objects.create(name=text("module"), description=text("module description"), **inside)
    plane.ModuleIssue.objects.create(module=module, issue=issue, **inside)
    plane.ModuleUserProperties.objects.create(module=module, user=author, **inside)
    plane.ModuleLink.objects.create(module=module, title=text("module link"), url="https://example.com", **inside)
    old_module = plane.Module.objects.create(name=text("archived module"), archived_at=now, **inside)

    def page(name, mark, access):
        page = plane.Page.objects.create(
            name=mark(name),
            description_html=f"<p>{mark(f'{name}, text')}</p>",
            owned_by=author,
            access=access,
            **anywhere,
        )
        plane.ProjectPage.objects.create(project=project, page=page, **anywhere)
        return page

    shared_page = page("page", text, plane.Page.PUBLIC_ACCESS)
    private_page = page("private page", partial(canary.mark, f"own_{side}"), plane.Page.PRIVATE_ACCESS)
    page_version = plane.PageVersion.objects.create(
        page=shared_page, owned_by=author, description_html=f"<p>{text('earlier page')}</p>", **anywhere
    )
    view = plane.IssueView.objects.create(
        name=text("saved view"), query={}, access=1, owned_by=author, workspace=workspace, **inside
    )
    return {
        "issue": issue,
        "archived_issue": archived,
        "intake_issue": waiting,
        "comment": comment,
        "file": file,
        "cycle": cycle,
        "archived_cycle": old_cycle,
        "module": module,
        "archived_module": old_module,
        "page": shared_page,
        "private_page": private_page,
        "page_version": page_version,
        "description_version": version(issue),
        "intake_description_version": version(waiting),
        "estimate": estimate,
        "state": state,
        "view": view,
    }


def _own(canary, side, project, author, content):
    """What the author of the project keeps for themselves, their department and team, a grant and an invitation."""

    def private(name):
        return canary.mark(f"own_{side}", name)

    workspace, issue = canary.workspace, content["issue"]
    inside = {"project": project}
    anywhere = {"workspace": workspace}
    own_view = plane.IssueView.objects.create(
        name=private("private view of all projects"), query={}, access=0, owned_by=author, **anywhere
    )
    draft = plane.DraftIssue.objects.create(name=private("draft"), workspace=workspace, **inside)
    sticky = plane.Sticky.objects.create(name=private("note to self"), owner=author, **anywhere)
    StickyPin.objects.create(sticky=sticky)
    plane.WorkspaceUserLink.objects.create(title=private("quick link"), url="https://x.test", owner=author, **anywhere)
    personal_task = PersonalTask(
        owner=author,
        title=private("personal task"),
        notes=private("personal task, notes"),
        checklist=[{"text": private("personal task, checklist"), "done": False}],
    )
    personal_task.save()
    folder = plane.UserFavorite.objects.create(
        name=private("folder of favourites"), is_folder=True, entity_type="folder", user=author, **anywhere
    )
    plane.UserFavorite.objects.create(
        entity_type="project", entity_identifier=project.id, user=author, parent=folder, project=project, **anywhere
    )
    for name, visited in {"issue": issue, "page": content["page"], "project": project}.items():
        plane.UserRecentVisit.objects.create(
            entity_name=name, entity_identifier=visited.id, user=author, project=project, **anywhere
        )
    plane.Notification.objects.create(
        workspace=workspace,
        project=project,
        receiver=author,
        triggered_by=author,
        sender="in_app:issue_activities:assigned",
        entity_name="issue",
        entity_identifier=issue.id,
        title=private("notice"),
        data={"issue": {"id": str(issue.id), "name": private("notice, item"), "identifier": project.identifier}},
    )
    plane.Notification.objects.create(
        workspace=workspace,
        project=project,
        receiver=author,
        sender="in_app:od",
        entity_name="od",
        entity_identifier=issue.id,
        title=private("our notice"),
        data={"od": {"kind": "x", "title": private("our notice, title"), "text": private("our notice, text")}},
    )
    plane.ExporterHistory.objects.create(
        workspace=workspace,
        project=[project.id],
        initiated_by=author,
        provider="csv",
        type="issue_exports",
        url=private("export"),
    )

    invite = plane.WorkspaceMemberInvite.objects.create(
        email=f"{canary.mark('invitation', f'invited address {side}')}@example.com",
        token=canary.mark("invitation_secret", "Plane's token"),
        **anywhere,
    )
    with changes.automatic():
        hashes = {name: canary.mark("invitation_secret", name) for name in ("token_hash", "mailed_hash")}
        Invitation.objects.create(
            invite=invite, expires_at=timezone.now() + timedelta(days=7), invited_by=author, **hashes
        )
        name = canary.mark(f"department_{side}", "department")
        department = Department.objects.create(name_en=name, code=f"DEP{side.upper()}")
        DepartmentMember.objects.create(department=department, user=author)
        place_folder = Folder.objects.create(department=department, name_en=canary.mark(f"folder_{side}", "folder"))
        ProjectPlace.objects.create(project=project, department=department, folder=place_folder)
        home = partial(canary.mark, f"home_{side}")
        DepartmentHome.objects.create(department=department, about_en=home("department home"))
        DepartmentLink.objects.create(department=department, title_en=home("quick link"), url="https://x.test")
        for order, pinned in enumerate((content["page"], content["private_page"])):
            DepartmentPin.objects.create(department=department, page=pinned, sort_order=order)
        team = Team.objects.create(name_en=canary.mark(f"team_{side}", "team"), department=department)
        TeamMember.objects.create(team=team, user=author)
        # A request to join, from an address without an account. Its deciders may read it.
        join = TeamJoin.objects.create(team=team, email=f"joiner-{side}@example.com", via=TeamJoin.ASK)
        # Everybody signed in may read the names of roles, so this one is not a marker.
        role = Role.objects.create(name_en="Reader", place_type="project", tier=5, permissions=["project.read"])
    grant = give([{"kind": "team", "id": team.id}], role, {"project": project.id})

    return {
        "workspace_view": own_view,
        "draft": draft,
        "folder": folder,
        "place_folder": place_folder,
        "personal_task": personal_task,
        "department": department,
        "team": team,
        "team_join": join,
        "role": role,
        "grant": grant,
        "invitation": invite,
        "workspace_membership": plane.WorkspaceMember.objects.get(member=author),
    }
