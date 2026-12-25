# SPDX-License-Identifier: AGPL-3.0-only

"""Runs a confirmed plan once: each checked action as the person, through the same gate and the same view as a press
on the screen.

A step runs in its own transaction, and the row of the step is written first. The row is unique, so a second Confirm,
or one sent again after the network failed, finds it and answers with what was done. A refusal rolls the step back,
row included, so that it can be corrected and confirmed again.
"""

import logging
import uuid
from datetime import timedelta
from typing import Callable, NamedTuple

from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html_join

from projectzero.ai import config
from projectzero.ai.assistant import actions, meta, recheck, run_kinds, seal, sight
from projectzero.ai.assistant import request as request_drafts
from projectzero.ai.run_models import Run, RunStep
from projectzero.core import audit, i18n, jobs
from projectzero.core.after_commit import tasks_after_commit
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.org.gate import inner
from projectzero.org.workspace import the_workspace

logger = logging.getLogger("projectzero.ai")

# How long a run is kept, so that a second Confirm and `runs/latest/` find it.
KEEP = timedelta(hours=24)
FORGET = "ai.runs.forget"
CHANGED_WITH_AI = "item.changed_with_ai"
CREATES = ("item.create", "personal.create")
# The names in Plane's refusals, as the fields of an action call them.
PLANE_NAMES = {"name": "title", "description_html": "description", "state": "state_id", "parent": "parent_id"}

audit.register_action(CHANGED_WITH_AI, "work_item", keys=("keys",))


class Thing(NamedTuple):
    kind: str
    id: uuid.UUID | None
    project_id: uuid.UUID | None = None


class Runner(NamedTuple):
    # `(request, fields, done) -> Thing`. `done` is {step number: Thing} of the steps done so far.
    run: Callable
    # `(user, action, fields) -> {field: value now}` for each field that differs from `before`, with the thing locked.
    changed: Callable | None = None
    # Whether `item.changed_with_ai` is written.
    is_recorded: bool = False


RUNNERS = {}


def register(kind, run, changed=None, is_recorded=False):
    if kind not in actions.KINDS:
        raise ValueError(f"{kind!r} is not an action")
    if kind in RUNNERS:
        raise ValueError(f"{kind!r} is registered already")
    RUNNERS[kind] = Runner(run, changed, is_recorded)


class Refused(Exception):
    """An address said no."""

    def __init__(self, status, data):
        super().__init__(status)
        self.status, self.data = status, data


def run(request, steps):
    """`{id, results}`. `steps` are {signed, fields, anyway}: the checked actions, with what the person corrected."""
    plan_id, results = confirm(request, steps)
    return {"id": str(plan_id), "results": results}


def confirm(request, steps):
    """Register the run and its expiry together. Each step still commits independently."""
    user = request.user
    if len(steps) > meta.MAX_STEPS:
        raise Invalid("too_many_steps", {"limit": meta.MAX_STEPS}, message_key="ai.too_many_steps")
    plan_id, read = _read(user, steps)
    chat_settings = config.for_capability("chat")
    if not chat_settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.assistant_ai_off")
    if not chat_settings["allow_agentic"]:
        raise Conflict("agentic_disabled", message_key="ai.agentic_disabled")
    # So that what our services record during the run carries the mark.
    getattr(request, "_request", request).pz_ai_assisted = True
    with transaction.atomic():
        held, is_new = Run.objects.get_or_create(id=plan_id, defaults={"user": user})
        if held.user_id != user.id:
            raise NotFound()
        if is_new:
            jobs.enqueue(FORGET, {}, run_at=held.created_at + KEEP, dedupe_key=FORGET)
    results, done = [], {}
    for n, action, corrected, anyway in read:
        results.append(_step(request, held, n, action, corrected, anyway, done))
    return plan_id, results


def latest(user):
    """The caller's newest run of the last day, with what each step did as far as the rows tell."""
    held = Run.objects.filter(user=user, created_at__gt=timezone.now() - KEEP).order_by("-created_at").first()
    if not held:
        return {"id": None}
    rows = held.steps.order_by("n")
    results = [_stored(user, row) if row.kind else _result(user, row.n, "done") for row in rows]
    return {"id": str(held.id), "at": held.created_at, "results": results}


def _read(user, steps):
    """The plan's ID and `(n, action, corrected, anyway)` in the plan's order. The one 404 body for anything wrong."""
    plans, read = set(), {}
    for step in steps:
        plan_id, n, action = seal.read(user, step["signed"])
        if n in read or action.get("kind") not in RUNNERS:
            raise NotFound()
        plans.add(plan_id)
        read[n] = (n, action, step["fields"], step["anyway"])
    if len(plans) != 1:
        raise NotFound()
    return uuid.UUID(plans.pop()), [read[n] for n in sorted(read)]


def _step(request, held, n, action, corrected, anyway, done):
    user = request.user
    if any(not _is_done(held, waited, done) for waited in action.get("after") or ()):
        return _result(user, n, "needs_step")
    try:
        with transaction.atomic(), tasks_after_commit():
            row, is_new = RunStep.objects.get_or_create(run=held, n=n)
            if not is_new:
                done[n] = Thing(row.kind or "personal", row.thing_id, row.project_id)
                return _stored(user, row)
            result = _do(request, row, action, corrected, anyway, done)
            if result["state"] != "done":
                transaction.set_rollback(True)
            return result
    except Exception as error:
        # An error saving the audit entry or committing also rolls back the step's dependency.
        done.pop(n, None)
        # Database exceptions can include the rejected row, including private task text.
        logger.error("A step of a confirmed plan failed (%s)", type(error).__name__)
        return _result(user, n, "failed", "not_done")


def _do(request, row, action, corrected, anyway, done):
    user, n = request.user, row.n
    if action["kind"] in (request_drafts.CREATE, request_drafts.SEND):
        try:
            thing = request_drafts.execute(request, row, action, corrected, done)
        except Refused as refused:
            return _result(user, n, "failed", _code(refused), fields=_named(refused.data, action["kind"]))
        return _complete(user, row, done, thing)
    # A move may read a project or state and discard fields of the original kind.
    # Check corrections before that lookup, including unknown keys set to null.
    allowed = actions.KINDS[action["kind"]].keys()
    if action["kind"] in CREATES and "project_id" in corrected:
        allowed = actions.KINDS["personal.create"].keys() | actions.KINDS["item.create"].keys()
    if wrong := recheck.invalid_values(corrected, allowed):
        return _result(user, n, "failed", "invalid", fields=sorted(wrong))
    kind, fields = _confirmed(user, action, corrected)
    if "parent" in fields:
        parent = fields["parent"]
        if isinstance(parent, str) and parent.startswith("s"):
            if parent != action["fields"].get("parent") or not parent[1:].isdigit():
                return _result(user, n, "failed", "invalid", fields=["parent"])
            prior = int(parent[1:])
            if prior not in action["after"] or prior not in done or done[prior].kind != "item":
                return _result(user, n, "needs_step")
            fields["parent"] = str(done[prior].id)
    code, names = recheck.check(user, kind, fields)
    if code:
        return _result(user, n, "failed", code, fields=names)
    if kind in run_kinds.EXISTING:
        code, names, now = run_kinds.prepare(user, action, fields)
        if code:
            return _result(user, n, "failed", code, fields=names)
        if now and not anyway:
            return _result(user, n, "changed", fields=sorted(now), now=now)
    if kind == "request.approve":
        # No correction, including "anyway", may change the signed target or override a stale review.
        if not sight.lock_approval(user, action):
            return _result(user, n, "failed", "approval_changed")
        fields["assignment_id"] = action["before"]["assignment_id"]
    runner = RUNNERS[kind]
    if runner.changed and not anyway:
        if now := runner.changed(user, action, fields):
            return _result(user, n, "changed", fields=sorted(now), now=now)
    try:
        thing = runner.run(request, fields, done)
    except Refused as refused:
        return _result(user, n, "failed", _code(refused), fields=_named(refused.data, kind))
    return _complete(user, row, done, thing, fields if runner.is_recorded else None)


def _complete(user, row, done, thing, recorded=None):
    n = row.n
    if thing.kind != "personal":
        row.kind, row.thing_id, row.project_id = thing.kind, thing.id, thing.project_id
        row.save(update_fields=["kind", "thing_id", "project_id"])
    shown = _shown(user, thing)
    if recorded is not None:
        audit.record(
            CHANGED_WITH_AI,
            actor=user,
            target_id=thing.id,
            target_ref=shown and shown["ref"],
            project_id=thing.project_id,
            after={"keys": sorted(recorded.keys() - {"project_id", "item_id", "_previous_modules"})},
            ai_assisted=True,
        )
    done[n] = thing
    return _result(user, n, "done", thing=shown)


def _is_done(held, n, done):
    """A step of this call that was done, or one done by an earlier Confirm of the same plan."""
    if n not in done:
        row = RunStep.objects.filter(run=held, n=n).first()
        if not row:
            return False
        done[n] = Thing(row.kind or "personal", row.thing_id, row.project_id)
    return True


def _confirmed(user, action, corrected):
    """The kind and the fields that run. "Create in" can turn a new work item into a personal task and back."""
    kind, fields = action["kind"], {**action["fields"], **corrected}
    if kind in CREATES and "project_id" in corrected:
        kind = "personal.create" if corrected["project_id"] is None else "item.create"
    if kind in run_kinds.EXISTING:
        return kind, {
            key: value
            for key, value in fields.items()
            if value is not None or key in ("start_date", "target_date", "due_on")
        }
    if kind != action["kind"]:
        fields = _moved(user, kind, fields)
    return kind, {name: value for name, value in fields.items() if value is not None}


# The fields of a new work item that a personal task has under another name.
TWINS = {"description": "notes", "target_date": "due_on"}


def _moved(user, kind, fields):
    """The fields of the other kind of new task. What it has no field for is left behind; the person sees it.

    A name that neither kind knows stays, so that the check refuses it."""
    known = {name for each in CREATES for name in actions.KINDS[each]}
    return _of(user, kind, fields) | {name: value for name, value in fields.items() if name not in known}


def _of(user, kind, fields):
    if kind == "personal.create":
        for item_name, own in TWINS.items():
            fields.setdefault(own, fields.get(item_name))
        if state := fields.get("state_id"):
            fields.setdefault("done", sight.is_finished(user, state))
        return {name: fields.get(name) for name in actions.KINDS[kind]}
    for item_name, own in TWINS.items():
        fields.setdefault(item_name, fields.get(own))
    if fields.get("done") and not fields.get("state_id"):
        finished = sight.first_finished(user, fields["project_id"])
        fields["state_id"] = finished and str(finished)
    return {name: fields.get(name) for name in actions.KINDS[kind]}


def call(request, method, path, data=None, headers=None):
    """The answer of the address, or `Refused`."""
    status, answer = inner.call(request, method, path, data, headers=headers)
    if status >= 400:
        raise Refused(status, answer)
    return answer


def _code(refused):
    match refused.status:
        case 404:
            return "not_found"
        case 403:
            return "no_right"
        case 410:
            return "gone"
        case 400 | 422:
            return "invalid"
        case 409 if isinstance(refused.data, dict) and refused.data.get("code") in ("type_closed", "request_changed"):
            return refused.data["code"]
    return "not_done"


def _named(data, kind):
    """The fields that a refusal names, as far as the action has them."""
    if not isinstance(data, dict):
        return []
    named = (data.get("details") or {}).get("fields") if "code" in data else data
    if kind in ("request.send", "request.draft") and isinstance(named, dict):
        return sorted(str(name) for name in named)
    names = {PLANE_NAMES.get(name, name) for name in (named if isinstance(named, dict) else ())}
    return sorted(names & actions.KINDS[kind].keys())


def _result(user, n, state, code=None, *, fields=(), thing=None, now=None):
    """A `Result`: never the answer of the address itself, only a code and its sentence."""
    message = i18n.t(f"ai.result_{code or state}", i18n.locale_of(user))
    return {
        "n": n,
        "state": state,
        "code": code,
        "message": message,
        "fields": list(fields),
        "thing": thing,
        "now": now or {},
    }


def _stored(user, row):
    return _result(user, row.n, "done", thing=_shown(user, Thing(row.kind or "personal", row.thing_id)))


def _shown(user, thing):
    """`{kind, id, ref, link}`, or None for a thing that the person cannot open now."""
    slug = the_workspace().slug
    if thing.kind in ("request", "draft"):
        ref = sight.approved_ref(user, thing.id) if thing.kind == "request" else sight.request_ref(user, thing.id)
        if not ref:
            return None
        return {"kind": "request", "id": str(thing.id), "ref": ref, "link": f"/{slug}/browse/{ref}/"}
    if thing.kind not in ("personal", "item"):
        return None
    if thing.kind == "personal":
        link = f"/{slug}/profile/{user.id}/personal-tasks"
        return {"kind": "personal", "id": thing.id and str(thing.id), "ref": None, "link": link}
    found = sight.item_ref(user, thing.id)
    if not found:
        return None
    issue_id, ref = found
    return {"kind": "item", "id": str(issue_id), "ref": ref, "link": f"/{slug}/browse/{ref}/"}


# The actions


def _paragraphs(text):
    return format_html_join("", "<p>{}</p>", ((line,) for line in text.splitlines()))


def _create_item(request, fields, done):
    project_id = uuid.UUID(str(fields["project_id"]))
    base = f"/api/workspaces/{the_workspace().slug}/projects/{project_id}/"
    sent = {"name": fields["title"]}
    if text := fields.get("description"):
        sent["description_html"] = _paragraphs(text)
    for name in ("state_id", "priority", "start_date", "target_date", "assignee_ids", "label_ids", "parent"):
        if name in fields:
            sent[name] = fields[name]
    created = call(request, "POST", f"{base}issues/", sent)
    if cycle := fields.get("cycle_id"):
        call(request, "POST", f"{base}cycles/{cycle}/cycle-issues/", {"issues": [created["id"]]})
    if modules := fields.get("module_ids"):
        call(request, "POST", f"{base}issues/{created['id']}/modules/", {"modules": modules, "removed_modules": []})
    return Thing("item", uuid.UUID(str(created["id"])), project_id)


def _create_personal(request, fields, done):
    created = call(request, "POST", "/api/pz/me/personal-tasks/", fields)
    return Thing("personal", uuid.UUID(str(created["id"])))


def _approve(request, fields, done):
    path = f"/api/pz/approvals/{fields['assignment_id']}/decide/"
    made = call(request, "POST", path, {"decision": "approve", "comment": fields.get("comment", "")})
    return Thing("request", uuid.UUID(str(made["request"]["id"])))


request_drafts.register_actions()
register("item.change", run_kinds.change_item, is_recorded=True)
register("item.comment", run_kinds.comment, is_recorded=True)
register("personal.change", run_kinds.change_personal)
register("personal.move", run_kinds.move_personal)
register("request.approve", _approve)
register("item.create", _create_item, is_recorded=True)
register("personal.create", _create_personal)


# Keeping runs for a day


@jobs.handler(FORGET)
def forget(payload):
    """Deletes the runs older than a day, and comes back when the oldest one left is."""
    Run.objects.filter(created_at__lte=timezone.now() - KEEP).delete()
    oldest = Run.objects.order_by("created_at").values_list("created_at", flat=True).first()
    if oldest:
        jobs.enqueue(FORGET, {}, run_at=oldest + KEEP, dedupe_key=FORGET)
