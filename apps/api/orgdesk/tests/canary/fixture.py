# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from types import SimpleNamespace

from crum import impersonate
from django.utils import timezone

from orgdesk.items.personal_models import PersonalTask
from orgdesk.org import changes
from orgdesk.org.models import Department, DepartmentMember, Group, GroupMember, Role
from orgdesk.tests.give import give
from plane.db import models as plane
from plane.license.models import Instance

SLUG = "northwind"


@dataclass
class Canary:
    """Two private projects with the same content. Every text in them is a marker that appears nowhere else."""

    workspace: plane.Workspace
    people: dict = field(default_factory=dict)
    # marker -> who may see it, as a key of `allow.ALLOW`
    markers: dict = field(default_factory=dict)
    # marker -> the field that holds it, for the message of a failed test
    fields: dict = field(default_factory=dict)
    # "a" and "b" -> name of an ID in `calls.py` -> ID
    ids: dict = field(default_factory=dict)
    project_a: plane.Project = None
    project_b: plane.Project = None
    item_a: plane.Issue = None
    item_b: plane.Issue = None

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
    plane.WorkspaceMember.objects.create(workspace=canary.workspace, member=user, role=15)
    plane.WorkspaceUserProperties.objects.create(workspace=canary.workspace, user=user)
    canary.people[name] = user
    return user


def build_canary():
    owner = plane.User.objects.create(email="owner@example.com", username=uuid.uuid4().hex, display_name="owner")
    Instance.objects.create(
        instance_name="x", instance_id="x", current_version="1", last_checked_at=timezone.now(), is_setup_done=True
    )
    canary = Canary(plane.Workspace.objects.create(name="Northwind", slug=SLUG, owner=owner))
    for side, name in {"a": "member", "b": "member_of_another_project"}.items():
        author = employee(canary, name)
        with impersonate(author):  # Plane writes the signed-in person into each row
            canary.ids[side], item = _project(canary, side, author)
        setattr(canary, f"project_{side}", item.project)
        setattr(canary, f"item_{side}", item)
    # One relation between the projects. Plane shows the item on its other side to people who may not open it.
    plane.IssueRelation.objects.create(
        issue=canary.item_b, related_issue=canary.item_a, relation_type="blocked_by", project=canary.project_b
    )
    return canary


def _project(canary, side, author):
    """A project, one item and everything that belongs to it. Returns the IDs and the item."""
    shared, own = f"item_{side}", f"own_{side}"

    def text(name):
        return canary.mark(shared, name)

    def private(name):
        return canary.mark(own, name)

    workspace, now = canary.workspace, timezone.now()
    project = plane.Project.objects.create(
        name=text("project name"),
        description=text("project description"),
        identifier=f"CAN{side.upper()}",
        workspace=workspace,
        network=0,
        guest_view_all_features=True,
        cycle_view=True,
        module_view=True,
        issue_views_view=True,
        intake_view=True,
    )
    inside = {"project": project}
    anywhere = {"workspace": workspace}
    plane.ProjectIdentifier.objects.create(name=project.identifier, project=project, workspace=workspace)
    membership = plane.ProjectMember.objects.create(project=project, member=author, role=15)
    estimate = plane.Estimate.objects.create(name=text("estimate"), **inside)
    point = plane.EstimatePoint.objects.create(estimate=estimate, value=text("estimate point")[:255], **inside)
    project.estimate = estimate
    project.save()
    state = plane.State.objects.create(name=text("state"), default=True, group="started", **inside)
    triage = plane.State.objects.create(name=text("intake state"), group="triage", is_triage=True, **inside)
    label = plane.Label.objects.create(name=text("label"), workspace=workspace, **inside)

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
    private_page = page("private page", private, plane.Page.PRIVATE_ACCESS)
    page_version = plane.PageVersion.objects.create(
        page=shared_page, owned_by=author, description_html=f"<p>{text('earlier page')}</p>", **anywhere
    )
    view = plane.IssueView.objects.create(
        name=text("saved view"), query={}, access=1, owned_by=author, workspace=workspace, **inside
    )
    own_view = plane.IssueView.objects.create(
        name=private("private view of all projects"), query={}, access=0, owned_by=author, **anywhere
    )

    # What a person keeps for themselves.
    draft = plane.DraftIssue.objects.create(name=private("draft"), workspace=workspace, **inside)
    plane.Sticky.objects.create(name=private("note to self"), owner=author, **anywhere)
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
    for name, visited in {"issue": issue, "page": shared_page, "project": project}.items():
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

    with changes.automatic():
        name = canary.mark(f"department_{side}", "department")
        department = Department.objects.create(name_en=name, code=f"CAN{side.upper()}")
        DepartmentMember.objects.create(department=department, user=author)
        group = Group.objects.create(name_en=canary.mark("group", f"group {side}"))
        GroupMember.objects.create(group=group, user=author)
        # Everybody signed in may read the names of roles, so this one is not a marker.
        role = Role.objects.create(name_en="Reader", place_type="project", tier=5, permissions=["project.read"])
    grant = give([{"kind": "group", "id": group.id}], role, {"project": project.id})

    ids = {
        "project": project,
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
        "workspace_view": own_view,
        "draft": draft,
        "folder": folder,
        "personal_task": personal_task,
        "membership": membership,
        "person": author,
        "department": department,
        "group": group,
        "role": role,
        "grant": grant,
    }
    names = {"identifier": project.identifier, "number": str(issue.sequence_id)}
    return SimpleNamespace(**{name: str(row.id) for name, row in ids.items()}, **names), issue
