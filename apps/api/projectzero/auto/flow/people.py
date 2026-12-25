# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps that tell or ask people."""

from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID

from django.utils import timezone

from projectzero.auto import actions
from projectzero.auto.flow import data, scope, steps
from projectzero.auto.flow.steps import INSIDE, Done, Field, Wait
from projectzero.auto.flow_models import Approval
from projectzero.auto.registry import Bad
from projectzero.core import email_rules, hooks, mail, notify
from projectzero.core.notify_models import NotifyPref
from projectzero.org import people
from plane.db.models import IssueAssignee, User

MESSAGE, EMAIL, APPROVAL = "auto.message", "auto.email", "auto.approval"
MOST_EMAILS = 20


def _unanswered(user_id, ids):
    """The questions that are still open and that the person has not answered."""
    asked = Approval.objects.filter(id__in=ids, closed_at=None, people__contains=[str(user_id)])
    return {str(id) for id in asked.exclude(answers__has_key=str(user_id)).values_list("id", flat=True)}


notify.register_kind(MESSAGE, about_item=False, private=True)
notify.register_kind(EMAIL, about_item=False, private=True)
notify.register_kind(APPROVAL, needs_action=True, about_item=False, private=True, waits=_unanswered)

PEOPLE = Field("to", "people", required=True, templated=True)
ABOUT = Field("item", "item", templated=True)


def ids_of(ctx, entries, issue=None):
    """IDs, as texts, of the active people in a checked `people` setting. The words are about the item."""
    found = {each["person"] for each in entries if isinstance(each, dict)}
    if issue and "creator" in entries and issue.created_by_id:
        found.add(str(issue.created_by_id))
    if steps.STARTER in entries and ctx.run.starter:
        found.add(str(ctx.run.starter.id))
    if issue and "assignees" in entries:
        rows = IssueAssignee.objects.filter(issue_id=issue.id)
        found |= {str(id) for id in rows.values_list("assignee_id", flat=True)}
    return {str(id) for id in people.active().filter(id__in=found).values_list("id", flat=True)}


def about(ctx, value):
    """The task or request that a setting names, as far as the flow reaches, with what a click on a notice opens."""
    request = next(iter(data.requests(ctx.author, [scope.uuid_of(value)])), None)
    if not request:
        issue = data.target(ctx, value)
        return SimpleNamespace(id=issue.id, created_by_id=issue.created_by_id, open={"type": "work_item"})
    is_near = scope.uuid_of(request["department"]) in scope.departments(ctx.author.id, ctx.place)
    if not is_near and not data.made_here(ctx, "request", request["id"]):
        raise Bad("target_gone")
    opens = {"type": "request", "id": request["id"], "number": request["code"]}
    return SimpleNamespace(id=UUID(request["id"]), created_by_id=data.asker(request["id"]), open=opens)


def item_of(ctx, value=None):
    """What the step is about. Without one of its own it is what started the flow, if that is still there."""
    if value:
        return about(ctx, value)
    try:
        return about(ctx, ctx.run.issue_id) if ctx.run.issue_id else None
    except Bad:
        return None


@steps.register(
    "notify",
    "people",
    icon="bell",
    effect=INSIDE,
    fields=(
        PEOPLE,
        Field("title", "text", templated=True, most=120),
        Field("text", "long_text", required=True, templated=True, most=500),
        ABOUT,
    ),
    sample={"told": 1},
)
def tell(ctx, params):
    item = item_of(ctx, params["item"])
    ids = ids_of(ctx, params["to"], item)
    if item:
        ids = {id for id in ids if hooks.call("can_open", UUID(id), item.id, default=False)}
    if ids:
        title = "notices.auto_message_title" if params["title"] else "notices.auto_rule_title"
        told = {"title": params["title"], "text": params["text"]}
        where = {"item_id": item.id, "open": item.open} if item else {"place": ctx.place}
        kind = actions.NOTICE if item else MESSAGE
        notify.send(kind, ids, title_key=title, text_key="notices.auto_rule_text", params=told, **where)
    return {"told": len(ids)}


@steps.register(
    "send_email",
    "people",
    icon="mail",
    effect=INSIDE,
    fields=(
        Field("to", "people", required=True, templated=True, emails=True),
        Field("subject", "text", required=True, templated=True, most=200),
        Field("text", "long_text", required=True, templated=True),
        Field("reply_to", "people", templated=True, emails=True),
    ),
    available=lambda user_id, place: "email_is_off" if email_rules.state(EMAIL) == email_rules.State.OFF else None,
    sample={"sent": 1},
)
def send_email(ctx, params):
    item = item_of(ctx)
    to = addresses(ctx, params["to"], item)
    if not to:
        raise Bad("nobody")
    if len(to) > MOST_EMAILS:
        raise Bad("too_many")
    refused = NotifyPref.objects.filter(kind=EMAIL, email=False, user__email__in=to)
    if email_rules.state(EMAIL) != email_rules.State.REQUIRED:
        to -= set(refused.values_list("user__email", flat=True))
    reply_to = sorted(addresses(ctx, params["reply_to"] or [], item))
    for address in sorted(to):
        # One email each, so that nobody reads the address of another.
        content = {"title": params["subject"], "text": params["text"]}
        mail.send(address, EMAIL, "message", content, private=True, reply_to=reply_to)
    return {"sent": len(to)}


def addresses(ctx, entries, item):
    ids = ids_of(ctx, entries, item)
    own = User.objects.filter(id__in=ids).values_list("email", flat=True)
    given = {each.lower() for each in entries if isinstance(each, str) and "@" in each}
    # Whoever left keeps no way to be written to by the name of their account.
    gone = User.objects.filter(is_active=False, email__in=given).values_list("email", flat=True)
    return {*own, *given} - set(gone)


def _answered(ctx, row):
    """The answers that are there, or the port "late" when the time is over."""
    approval = Approval.objects.get(step=row)
    port = decided(approval)
    if port is None and timezone.now() < row.due_at:
        return Wait(row.due_at, row.output)
    if approval.closed_at is None:
        Approval.objects.filter(id=approval.id).update(closed_at=timezone.now())
    answers = [
        {"by": data.person(user), **approval.answers[str(user.id)]}
        for user in User.objects.filter(id__in=approval.answers).order_by("display_name", "id")
    ]
    notes = [answer["note"] for answer in answers if answer["note"]]
    return Done({"approved": port == "approved", "answers": answers, "note": "\n".join(notes)}, port or "late")


def decided(approval):
    """One "no" is enough for a no. A yes takes one or all, as the step says."""
    answers = [answer["approve"] for answer in approval.answers.values()]
    if not all(answers):
        return "rejected"
    return "approved" if len(answers) >= (len(approval.people) if approval.need == "all" else 1) else None


@steps.register(
    "ask_approval",
    "people",
    icon="stamp",
    effect=INSIDE,
    ports=("approved", "rejected", "late"),
    fields=(
        Field("people", "people", required=True, templated=True),
        Field("need", "choice", required=True, default="any", options=("any", "all")),
        Field("title", "text", required=True, templated=True),
        Field("text", "long_text", templated=True, most=2000),
        Field("days_to_answer", "number", required=True, default=7, least=1, most=30),
        steps.SHOWN_AS,
    ),
    resume=_answered,
    sample={"approved": True, "answers": [], "note": ""},
)
def ask(ctx, params):
    item = item_of(ctx)
    ids = ids_of(ctx, params["people"], item)
    if not ids:
        raise Bad("nobody")
    asked = {"people": sorted(ids), "need": params["need"], "title": params["title"], "text": params["text"]}
    approval, asker = Approval.objects.create(step=ctx.step, **asked), ctx.run.shown(params["shown_as"])
    notify.send(
        APPROVAL,
        ids,
        place=ctx.place,
        title_key="notices.auto_approval_title",
        text_key="notices.auto_approval_asked" if asker.is_bot else "notices.auto_approval_text",
        params={"title": params["title"], "name": asker.display_name},
        open={"type": "automation_approval", "id": str(approval.id)},
    )
    until = min(timezone.now() + timedelta(days=float(params["days_to_answer"])), ctx.latest)
    return Wait(until, {"asked": len(ids)})
