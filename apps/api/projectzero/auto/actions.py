# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Allowlisted project actions. Each runs as the rule's author, in the caller's transaction."""

import json
import re
from datetime import timedelta
from functools import wraps
from uuid import UUID
from zoneinfo import ZoneInfo

from crum import impersonate
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.utils.html import format_html_join
from rest_framework.exceptions import ValidationError

from projectzero.auto import kinds, registry
from projectzero.auto.events import project_items
from projectzero.core import acting, audit, i18n, notify
from projectzero.core.errors import PzError
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items import item_values
from projectzero.org import access
from projectzero.org.gate.project import WRITE_LEVEL
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import create_comment_activity, create_issue_activity, update_issue_activity
from plane.db.models import IssueActivity, IssueAssignee, IssueComment, IssueRelation, IssueSubscriber, ProjectMember

NOTICE = "auto.rule_notice"
AUDIT = "item.automated"
MACRO = re.compile(r"\{(code|title)\}")

notify.register_kind(NOTICE, private=True)
audit.register_action(AUDIT, "work_item", keys=("kind",))


def _reference(issue):
    return f"{issue.project.identifier}-{issue.sequence_id}"


def _writer(actor, project_id):
    return (
        actor.is_active
        and access.can(actor.id, PROJECT_ITEMS_WRITE, {PROJECT: project_id})
        and (
            ProjectMember.objects.filter(
                project_id=project_id, member_id=actor.id, is_active=True, role__gte=WRITE_LEVEL
            ).exists()
        )
    )


def locked(actor, project_id, issue_id):
    """The task for a change by this person, or `Bad`."""
    rows = project_items().select_related("project").select_for_update(of=("self",))
    target = rows.filter(id=issue_id, project_id=project_id).first()
    if not target:
        raise registry.Bad("target_gone")
    if not _writer(actor, target.project_id) or not access.can_open(actor.id, target.id):
        raise registry.Bad("not_allowed")
    return target


def recorded(rule, issue, kind):
    audit.record(
        AUDIT,
        actor=rule.author,
        project_id=issue.project_id,
        target_id=issue.id,
        target_ref=_reference(issue),
        rule_id=rule.id,
        after={"kind": kind},
    )
    return issue


def _action(kind):
    def bind(fn):
        @registry.runs(kind)
        @wraps(fn)
        def acting(rule, issue, params):
            actor = rule.author
            if not rule.project_id or issue.project_id != rule.project_id:
                raise registry.Bad("target_gone")
            target = locked(actor, rule.project_id, issue.id)
            try:
                registry.get_action(kind).check(params, rule.place, actor.id)
                with impersonate(actor):
                    changed = fn(rule, target, params)
            except (registry.Bad, PzError, ValidationError):
                raise registry.Bad("not_allowed") from None
            return None if changed is None else recorded(rule, changed, kind)

        return acting

    return bind


def _activity(rule, issue, build, data, before=None):
    """Use Plane's ordinary history builders inside the transaction, without dispatching Celery tasks."""
    entries = []
    build(
        requested_data=json.dumps(data, cls=DjangoJSONEncoder),
        current_instance=None if before is None else json.dumps(before, cls=DjangoJSONEncoder),
        actor_id=str(acting.shown(rule.author).id),
        issue_id=issue.id,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        epoch=int(timezone.now().timestamp()),
        issue_activities=entries,
    )
    if entries:
        IssueActivity.objects.bulk_create(entries)


def _change(issue, data):
    serializer = IssueCreateSerializer(issue, data=data, partial=True, context={"project_id": issue.project_id})
    serializer.is_valid(raise_exception=True)
    return serializer.save()


def _paragraphs(text):
    return format_html_join("", "<p>{}</p>", ((line,) for line in text.splitlines()))


def _assignees(issue):
    return IssueAssignee.objects.filter(issue_id=issue.id, project_id=issue.project_id)


@_action("assign")
def assign(rule, issue, params):
    rows = _assignees(issue)
    current = set(rows.values_list("assignee_id", flat=True))
    wanted = {UUID(str(id)) for id in params["user_ids"]}
    if params["mode"] == "add":
        wanted |= current
    if current == wanted:
        return None
    rows.filter(assignee_id__in=current - wanted).delete()
    IssueAssignee.objects.bulk_create(
        IssueAssignee(
            issue=issue,
            assignee_id=user_id,
            project_id=issue.project_id,
            workspace_id=issue.workspace_id,
            created_by_id=acting.shown(rule.author).id,
            updated_by_id=acting.shown(rule.author).id,
        )
        for user_id in sorted(wanted - current)
    )
    issue.save(update_fields=["updated_by", "updated_at"])
    _activity(rule, issue, update_issue_activity, {"assignee_ids": sorted(wanted)}, {"assignee_ids": sorted(current)})
    return issue


@_action("set_status")
def set_status(rule, issue, params):
    state_id = UUID(str(params["state_id"]))
    if issue.state_id == state_id:
        return None
    before = {"state_id": issue.state_id}
    data = {"state_id": state_id}
    changed = _change(issue, data)
    _activity(rule, changed, update_issue_activity, data, before)
    return changed


def _date(value):
    if not isinstance(value, dict):
        return value
    relative = value["relative"]
    zone = ZoneInfo(OrgSettings.get().timezone)
    day = timezone.localdate(timezone=zone)
    if relative != "today":
        day += timedelta(days=int(relative.split(":")[1]))
    return day.isoformat()


@_action("set_field")
def set_field(rule, issue, params):
    key = params["key"]
    value = _date(params["value"])
    if key.startswith(kinds.PREFIX):
        item_values.write(rule.author, issue.id, {key.removeprefix(kinds.PREFIX): value})
        return issue
    old = getattr(issue, key)
    if key in kinds.DATES and old is not None:
        old = old.isoformat()
    if old == value:
        return None
    data = {key: value}
    dates = {name: data.get(name, getattr(issue, name)) for name in kinds.DATES}
    start, end = (str(dates[name]) for name in ("start_date", "target_date"))
    if all(dates.values()) and start > end:
        raise registry.Bad("not_allowed")
    changed = _change(issue, data)
    _activity(rule, changed, update_issue_activity, data, {key: old})
    return changed


def written(rule, text):
    """The text as HTML. Under the name of a person it says that they have not written it themselves."""
    actor = acting.shown(rule.author)
    if not actor.is_bot:
        text = f"{text}\n{i18n.t('automation.written_by', i18n.locale_of(actor), name=rule.name)}"
    return _paragraphs(text)


@_action("comment")
def comment(rule, issue, params):
    html = written(rule, params["text"])
    made = IssueComment.objects.create(
        issue=issue,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        actor=acting.shown(rule.author),
        comment_html=html,
    )
    issue.save(update_fields=["updated_by", "updated_at"])
    _activity(rule, issue, create_comment_activity, {"id": made.id, "comment_html": html})
    return issue


@_action("notify")
def tell(rule, issue, params):
    recipients = set()
    for recipient in params["to"]:
        if recipient == "creator" and issue.created_by_id:
            recipients.add(issue.created_by_id)
        elif recipient == "assignees":
            recipients.update(_assignees(issue).values_list("assignee_id", flat=True))
        elif isinstance(recipient, dict):
            recipients.add(UUID(str(recipient["person"])))
    if not recipients:
        return None
    notify.send(
        NOTICE,
        recipients,
        item_id=issue.id,
        title_key="notices.auto_rule_title",
        text_key="notices.auto_rule_text",
        params={"text": params["text"]},
        open={"type": "work_item"},
    )
    return issue


@_action("follow")
def follow(rule, issue, params):
    changed = False
    for id in sorted({UUID(str(id)) for id in params["user_ids"]}):
        if not access.can_open(id, issue.id):
            continue
        _, added = IssueSubscriber.objects.get_or_create(
            issue_id=issue.id,
            subscriber_id=id,
            project_id=issue.project_id,
            workspace_id=issue.workspace_id,
        )
        changed |= added
    return issue if changed else None


def _new_task(rule, workspace_id, project_id, title, description, **more):
    target = (
        kinds.projects(rule.author_id, PROJECT_ITEMS_WRITE).filter(pk=project_id, workspace_id=workspace_id).first()
    )
    if not target or not _writer(rule.author, target.id):
        raise registry.Bad("not_allowed")

    data = {"name": title, "description_html": _paragraphs(description), **more}
    serializer = IssueCreateSerializer(
        data=data,
        context={
            "project_id": target.id,
            "workspace_id": target.workspace_id,
            "default_assignee_id": target.default_assignee_id,
        },
    )
    serializer.is_valid(raise_exception=True)
    made = serializer.save()
    _activity(rule, made, create_issue_activity, data)
    return made


def relate(issue, made):
    IssueRelation.objects.create(
        issue=issue,
        related_issue=made,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        relation_type="relates_to",
    )


def create_from_request(rule, issue, params, code):
    """A number is the only reference allowed to leave a sealed request queue."""
    title = params["title"]
    description = params.get("description", "")
    if "{code}" not in title and "{code}" not in description:
        description = f"{description}\n{code}".strip()
    made = _new_task(
        rule,
        issue.workspace_id,
        params["project_id"],
        title.replace("{code}", code),
        description.replace("{code}", code),
    )
    return recorded(rule, made, "create_task")


@_action("create_task")
def create_task(rule, issue, params):
    def replace(text):
        values = {"code": _reference(issue), "title": issue.name}
        return MACRO.sub(lambda found: values[found[1]], text)

    made = _new_task(
        rule, issue.workspace_id, params["project_id"], replace(params["title"]), replace(params.get("description", ""))
    )
    relate(issue, made)
    return made
