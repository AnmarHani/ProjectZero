# SPDX-License-Identifier: AGPL-3.0-only

"""What people hear about a request: when they have to act, and when theirs changes.

Every notice about a request is sent from here and follows an event. It names the request by its number and holds
nothing that a person wrote in it, because it is stored, listed and mailed. Who is told follows from the functions that
also decide who may act. Whoever did the thing is not told of it.
"""

from collections import defaultdict

from projectzero.core import i18n, notify
from projectzero.core.permissions import ORG_ACCESS_MANAGE, ORG_REQUESTS_READ_SHARED, ORGANIZATION
from projectzero.org import access, automation_account, people, service_accounts
from projectzero.org.access import managers
from projectzero.req import events, queues, types, visibility
from projectzero.req.content import assignee
from projectzero.req.models import Assignment, Request, Status, Step
from projectzero.req.service import comments, lifecycle, purge

Standard = Status.Standard
Asked = Assignment.State


def _register(name, **rules):
    notify.register_kind(f"request.{name}", label_key=f"request_notices.{name}_kind", **rules)


def _decision_waits(user_id, ids):
    """For themselves or for somebody on leave. Once they or another decided, or they were taken off the step, or the
    request ended, nothing waits."""
    waiting = Assignment.objects.turn_of(user_id).filter(state=Asked.WAITING, request_id__in=ids)
    return {str(id) for id in waiting.values_list("request_id", flat=True)}


def _waits_while(standard):
    """Whoever asked has to act while the request has this status and they can still open it."""

    def waits(user_id, ids):
        found = Request.objects.visible_to(user_id).filter(pk__in=ids, status__standard=standard)
        return {str(id) for id in found.values_list("pk", flat=True)}

    return waits


def _deletion_waits(user_id, ids):
    return {
        str(request.pk)
        for request in Request.objects.visible_to(user_id).filter(pk__in=ids)
        if purge.may_agree(request, user_id)
    }


# The preferences list them in this order.
_register("approval_needed", needs_action=True, waits=_decision_waits)
_register("changes_requested", needs_action=True, waits=_waits_while(Standard.CHANGES_REQUESTED))
_register("answer_needed", needs_action=True, waits=_waits_while(Standard.WAITING_FOR_REQUESTER))
_register("confirm_needed", needs_action=True, waits=_waits_while(Standard.RESOLVED))
_register("assigned", needs_action=True)
_register("no_approver", needs_action=True, about_item=False)
_register("approved")
_register("rejected")
_register("progress")
_register("comment")
_register("mentioned")
_register("in_queue")
_register("target_near")
_register("target_missed")
_register("cancelled")
_register("sent_for_you")
_register("shared")
_register("deletion_asked", needs_action=True, waits=_deletion_waits)
_register("deletion", about_item=False)


@events.on("submitted")
def _sent_for_somebody(request, actor, **data):
    """Once, not again when it is sent after changes."""
    if request.cycle == 1 and request.requester_id != request.submitted_by_id:
        _tell("sent_for_you", {request.requester_id} - {None}, request, actor)


@events.on("step_started")
def _ask(request, actor, step, **data):
    """Also whoever has just approved the step before this one: they have to act again."""
    asked = Assignment.objects.of(request).filter(state__in=(Asked.WAITING, Asked.UPCOMING))
    # They read no private note from now on, so nothing may tell them any more that there was one.
    _forget(request, asked)
    _tell("approval_needed", _approvers(asked.filter(step=step)), request, step=step)


@events.on("stand_in_changed")
def _stands_in(request, actor, assignment, previous):
    """Whoever does not stand in any more cannot open it, unless they could before."""
    for user_id in {previous, assignment.stand_in_id} - {None}:
        notify.forget(user_id, item_id=request.issue_id)
    if assignment.stand_in_id:
        more = {"approver": assignment.approver.display_name}
        told = {"title": "stand_in", "text": "stand_in", "more": more}
        _tell("approval_needed", {assignment.stand_in_id}, request, step=assignment.step, **told)


@events.on("step_reminder")
def _remind(request, actor, step):
    waiting = Assignment.objects.of(request).filter(step=step, state=Asked.WAITING)
    _tell("approval_needed", _asked(waiting), request, step=step, title="reminder", text="reminder")


@events.on("step_late")
def _late(request, actor, step):
    asked = Assignment.objects.of(request).filter(step=step, state__in=(Asked.WAITING, Asked.DECIDED))
    readers = _asked(asked) | _askers(request) | managers.department_managers(request.department_id)
    _tell("progress", readers, request, step=step, title="late", text="late")


@events.on("still_blocked")
def _still_blocked(request, actor, step):
    """A day later its department hears of it too. The org admins were told at once."""
    readers = managers.department_managers(request.department_id)
    _tell("progress", readers, request, step=step, title="still_blocked", text="still_blocked")


@events.on("step_handed_over")
def _handed_over(request, actor, step, approvers):
    _forget(request, Assignment.objects.of(request).filter(step=step, approver_id__in=approvers))
    _tell("approval_needed", approvers, request, step=step, title="hand_over", text="hand_over")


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
    here = Assignment.objects.of(request).filter(step=step)
    _forget(request, here.filter(state=Asked.SUPERSEDED))
    made = here.filter(state=Asked.DECIDED)
    # Only one of the two decided. The approver can still read it, the other cannot.
    decided = set(Assignment.objects.stood_in().filter(step=step).values_list("stand_in", flat=True))
    for user_id in _asked(made) - _approvers(made) - decided:
        notify.forget(user_id, item_id=request.issue_id)
    for user_id in _approvers(made) | {actor.id}:
        notify.mark_read(user_id, "request.approval_needed", item_id=request.issue_id)


@events.on("changes_requested")
def _sent_back(request, actor, **data):
    _tell("changes_requested", _askers(request), request, actor)


@events.on("rejected")
def _rejected(request, actor, step, **data):
    _tell("rejected", _askers(request), request, actor, step=step)


@events.on("opened")
def _opened(request, actor, **data):
    if Step.objects.approved(request).exists():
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


@events.on("status_renamed")
def _status_renamed(request, actor, **data):
    """Another of the department's own names for the same standard status."""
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


@events.on("mentioned")
def _mentioned(request, actor, private, mentioned, **data):
    _tell("mentioned", mentioned, request, actor, text="mentioned_in_note" if private else None)


@events.on("commented")
def _commented(request, actor, private, mentioned=frozenset(), **data):
    """Whoever is named in it hears that, and not once more that there is a comment."""
    _mentioned(request, actor, private, mentioned)
    if private:
        doing = _holder(request) | managers.department_managers(request.department_id)
        readers = {id for id in doing if comments.may_see_private(id, request, visibility.lines(id, request))}
        _tell("comment", readers - mentioned, request, actor, title="private_note", text="private_note")
        return
    has_it = {id for id in _holder(request) if lifecycle.has(request, id)}
    _tell("comment", (_askers(request) | (has_it or types.resolvers(request.type))) - mentioned, request, actor)


@events.on("target_near")
def _little_time(request, actor, kind):
    managing = managers.department_managers(request.department_id)
    _tell("target_near", _holder(request) or managing, request, text=f"target_near_{kind}")


@events.on("target_missed")
def _no_time(request, actor, kind):
    managing = managers.department_managers(request.department_id)
    _tell("target_missed", _holder(request) | managing, request, text=f"target_missed_{kind}")


@events.on("shared")
def _shared(request, actor, **data):
    _tell("shared", access.holders(ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True}), request, actor)


@events.on("unshared")
def _unshared(request, actor, **data):
    for user_id in access.holders(ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True}):
        if not visibility.lines(user_id, request):
            notify.forget(user_id, item_id=request.issue_id)


@events.on("deletion_asked")
def _asked_to_delete(request, actor):
    _tell("deletion_asked", managers.department_managers(request.department_id), request, actor)


@events.on("kept")
def _kept(request, actor, asked_by):
    for user_id in managers.department_managers(request.department_id):
        notify.mark_read(user_id, "request.deletion_asked", item_id=request.issue_id)
    _tell_without_it("kept", {asked_by.id}, request, actor)


@events.on("purged")
def _purged(request, actor, asked_by):
    _tell_without_it("purged", _askers(request) | {asked_by.id}, request, actor)


def _tell_without_it(name, user_ids, request, actor):
    """Its number only: the org admin who asked cannot open it, and later nobody can."""
    notify.send(
        "request.deletion",
        user_ids - {actor.id},
        title_key=f"request_notices.{name}_title",
        text_key=f"request_notices.{name}_text",
        params={"number": queues.number(request.issue)},
    )


def _askers(request):
    """With those who look after it when a service account sent it. The account itself reads no notices."""
    return {request.requester_id, request.submitted_by_id, *service_accounts.keepers(request.submitted_by_id)} - {None}


def _holder(request):
    return {person.id for person in assignee.all_of(request)}


def _approvers(assignments):
    return set(assignments.values_list("approver", flat=True)) - {None}


def _asked(assignments):
    """The approvers and whoever stands in for them."""
    return _approvers(assignments) | set(assignments.values_list("stand_in", flat=True)) - {None}


def _forget(request, assignments):
    for user_id in _asked(assignments):
        notify.forget(user_id, item_id=request.issue_id)


def _forget_holder(request, previous):
    """If they do not have it any more."""
    if previous and previous.id not in _holder(request):
        notify.forget(previous.id, item_id=request.issue_id)


def _tell(name, user_ids, request, actor=None, *, title=None, text=None, step=None, more=None):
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
            params=_params(request, actor, step, locale) | (more or {}),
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
        "name": actor and automation_account.called(actor, locale),
        "requester": request.sender and automation_account.called(request.sender, locale),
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
