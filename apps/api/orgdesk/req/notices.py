# SPDX-License-Identifier: AGPL-3.0-only

"""What people hear about a request: when they have to act, and when theirs changes (FR-14.2).

Every notice about a request is sent from here and follows an event. It names the request by its number and holds
nothing that a person wrote in it, because it is stored, listed and mailed. Who is told follows from the functions that
also decide who may act. Whoever did the thing is not told of it.
"""

from collections import defaultdict

from orgdesk.core import i18n, notify
from orgdesk.core.permissions import ORG_ACCESS_MANAGE, ORGANIZATION
from orgdesk.org import access, people
from orgdesk.org.access import managers
from orgdesk.req import events, queues, types, visibility
from orgdesk.req.content import assignee
from orgdesk.req.models import Assignment, Status, Step
from orgdesk.req.service import comments, lifecycle

Standard = Status.Standard
Asked = Assignment.State


def _register(name, **rules):
    notify.register_kind(f"request.{name}", label_key=f"request_notices.{name}_kind", **rules)


# The preferences list them in this order.
_register("approval_needed", needs_action=True)
_register("changes_requested", needs_action=True)
_register("answer_needed", needs_action=True)
_register("confirm_needed", needs_action=True)
_register("assigned", needs_action=True)
_register("no_approver", needs_action=True, about_item=False)
_register("approved")
_register("rejected")
_register("progress")
_register("comment")
_register("in_queue")
_register("cancelled")


@events.on("step_started")
def _ask(request, actor, step, **data):
    """Also whoever has just approved the step before this one: they have to act again."""
    asked = Assignment.objects.of(request).filter(state__in=(Asked.WAITING, Asked.UPCOMING))
    # They read no private note from now on, so nothing may tell them any more that there was one.
    _forget(request, asked)
    _tell("approval_needed", _approvers(asked.filter(step=step)), request, step=step)


@events.on("step_blocked")
def _nobody_can_decide(request, actor, **data):
    """Org admins may know that there is such a request, not which one it is. Often the only one of them has asked for
    it, since any other could decide. So nobody is left out."""
    admins = access.holders(ORG_ACCESS_MANAGE, {ORGANIZATION: True})
    for locale, readers in _by_language(admins):
        notify.send(
            "request.no_approver",
            readers,
            place={"department": request.department_id},
            title_key="request_notices.no_approver_title",
            text_key="request_notices.no_approver_text",
            params={"type": _label(request.type.item_type, locale), "department": _label(request.department, locale)},
        )


@events.on("decided")
def _decided(request, actor, step, **data):
    """The others of the step are not needed any more. Whoever decided has done it and can still read the request."""
    _forget(request, Assignment.objects.of(request).filter(step=step, state=Asked.SUPERSEDED))
    notify.mark_read(actor.id, "request.approval_needed", item_id=request.issue_id)


@events.on("changes_requested")
def _sent_back(request, actor, **data):
    _tell("changes_requested", _askers(request), request, actor)


@events.on("rejected")
def _rejected(request, actor, step, **data):
    _tell("rejected", _askers(request), request, actor, step=step)


@events.on("opened")
def _opened(request, actor, **data):
    if Step.objects.of(request).exists():
        _tell("approved", _askers(request), request, actor)
    _tell("in_queue", types.resolvers(request.type), request, actor)


@events.on("taken")
def _taken(request, actor, **data):
    _tell("progress", _askers(request), request, actor, text="taken")


@events.on("assigned")
def _assigned(request, actor, resolver, previous, **data):
    _forget_holder(request, previous)
    _tell("assigned", {resolver.id}, request, actor)


@events.on("released")
def _released(request, actor, previous, **data):
    _forget_holder(request, previous)


@events.on("status_changed")
def _status_changed(request, actor, previous, **data):
    _forget_holder(request, previous)
    if actor is None:  # It follows from the answer of whoever asked, and the resolver hears of that.
        return
    if request.status.standard == Standard.WAITING_FOR_REQUESTER:
        _tell("answer_needed", _askers(request), request, actor)
    else:
        _tell("progress", _askers(request), request, actor, text="status_changed")


@events.on("resolved")
def _resolved(request, actor, **data):
    _tell("confirm_needed", _askers(request), request, actor)


@events.on("reopened")
def _reopened(request, actor, previous, **data):
    _forget_holder(request, previous)
    _tell("progress", _askers(request) | _holder(request), request, actor, text="reopened")


@events.on("closed")
def _closed(request, actor, **data):
    _tell("progress", _askers(request), request, actor, text="closed" if actor else "closed_by_itself")


@events.on("cancelled")
def _cancelled(request, actor, **data):
    if request.submitted_at is None:  # Nobody else knows of a draft.
        return
    _forget(request, Assignment.objects.of(request))
    _tell("cancelled", _holder(request), request, actor)


@events.on("commented")
def _commented(request, actor, private, **data):
    if private:
        doing = _holder(request) | managers.department_managers(request.department_id)
        readers = {id for id in doing if comments.may_see_private(id, request, visibility.lines(id, request))}
        _tell("comment", readers, request, actor, title="private_note", text="private_note")
        return
    has_it = {id for id in _holder(request) if lifecycle.has(request, id)}
    _tell("comment", _askers(request) | (has_it or types.resolvers(request.type)), request, actor)


def _askers(request):
    return {request.requester_id, request.submitted_by_id} - {None}


def _holder(request):
    holder = assignee.of(request)
    return {holder.id} if holder else set()


def _approvers(assignments):
    return set(assignments.values_list("approver", flat=True)) - {None}


def _forget(request, assignments):
    for user_id in _approvers(assignments):
        notify.forget(user_id, item_id=request.issue_id)


def _forget_holder(request, previous):
    """If they do not have it any more."""
    if previous and previous.id not in _holder(request):
        notify.forget(previous.id, item_id=request.issue_id)


def _tell(name, user_ids, request, actor=None, *, title=None, text=None, step=None):
    """`name` is that of the kind, and of its texts unless others are given. Emergency access is for reading once, so
    it brings no notices. `notify.send` asks about every other way to open the request."""
    told = user_ids - {actor and actor.id}
    told = {id for id in told if visibility.lines(id, request) != {"emergency"}}
    for locale, readers in _by_language(told):
        notify.send(
            f"request.{name}",
            readers,
            item_id=request.issue_id,
            title_key=f"request_notices.{title or name}_title",
            text_key=f"request_notices.{text or name}_text",
            params=_params(request, actor, step, locale),
            open={"type": "request", "id": str(request.pk), "number": queues.number(request.issue)},
        )


def _by_language(user_ids):
    """A type, a step or a status has a name in each language, and all readers of one `notify.send` get the same."""
    found = defaultdict(list)
    for user in people.active().filter(id__in=user_ids).select_related("profile"):
        found[i18n.locale_of(user)].append(user.id)
    return found.items()


def _params(request, actor, step, locale):
    """Never the title, an answer, or what somebody wrote in a comment or a decision."""
    params = {
        "name": actor and actor.display_name,
        "requester": request.submitted_by and request.submitted_by.display_name,
        "number": queues.number(request.issue),
        "type": _label(request.type.item_type, locale),
        "department": _label(request.department, locale),
        "status": _label(request.status, locale),
    }
    if step:
        at = {"number": step.number, "of": Step.objects.of(request).filter(cycle=step.cycle).count()}
        params["step"] = _label(step, locale)
        params["phrase"] = i18n.t("approvals.waiting", locale, **at, name=params["step"])
    return params


def _label(named, locale):
    return i18n.label(named.name_en, named.name_ar, locale)
