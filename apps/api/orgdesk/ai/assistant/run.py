# SPDX-License-Identifier: AGPL-3.0-only

"""Runs a confirmed plan once: each checked action as the person, through the same gate and the same view as a press
on the screen. `docs/design.md` 11.13, "Running once" and "Audit".

A step runs in its own transaction, and the row of the step is written first. The row is unique, so a second Confirm,
or one sent again after a broken connection, finds it and answers with what was done. A refusal rolls the step back,
row included, so that it can be corrected and confirmed again.
"""

import logging
import uuid
from datetime import timedelta
from typing import Callable, NamedTuple

from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html_join

from orgdesk.ai import config
from orgdesk.ai.assistant import actions, meta, recheck, seal
from orgdesk.ai.run_models import Run, RunStep
from orgdesk.core import audit, i18n, jobs
from orgdesk.core.after_commit import tasks_after_commit
from orgdesk.core.errors import Conflict, Invalid, NotFound
from orgdesk.org import access
from orgdesk.org.gate import inner
from orgdesk.org.workspace import the_workspace
from plane.db.models import Issue, Project, State

logger = logging.getLogger("orgdesk.ai")

# How long a run is kept, so that a second Confirm and `runs/latest/` find it (FR-34.43).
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
    user = request.user
    if len(steps) > meta.MAX_STEPS:
        raise Invalid("too_many_steps", {"limit": meta.MAX_STEPS}, message_key="ai.too_many_steps")
    plan_id, read = _read(user, steps)
    if not config.get()["enabled"]:
        raise Conflict("ai_off", message_key="ai.assistant_ai_off")
    # So that what our services record during the run carries the mark.
    getattr(request, "_request", request).od_ai_assisted = True
    held, is_new = Run.objects.get_or_create(id=plan_id, defaults={"user": user})
    if held.user_id != user.id:
        raise NotFound()
    if is_new:
        jobs.enqueue(FORGET, {}, run_at=held.created_at + KEEP, dedupe_key=FORGET)
    results, done = {}, {}
    for n, action, corrected, anyway in read:
        results[n] = _step(request, held, n, action, corrected, anyway, done)
    return {"id": str(plan_id), "results": list(results.values())}


def latest(user):
    """The caller's newest run of the last day, with what each step did as far as the rows tell."""
    held = Run.objects.filter(user=user, created_at__gte=timezone.now() - KEEP).order_by("-created_at").first()
    if not held:
        return {"id": None}
    rows = held.steps.order_by("n")
    return {"id": str(held.id), "at": held.created_at, "results": [_stored(user, row) for row in rows]}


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
    except Exception:
        # The step is undone with its row, and the others still run.
        logger.exception("A step of a confirmed plan failed")
        return _result(user, n, "failed", "not_done")


def _do(request, row, action, corrected, anyway, done):
    user, n = request.user, row.n
    kind, fields = _confirmed(action, corrected)
    code, names = recheck.check(user, kind, fields)
    if code:
        return _result(user, n, "failed", code, fields=names)
    runner = RUNNERS[kind]
    if runner.changed and not anyway:
        if now := runner.changed(user, action, fields):
            return _result(user, n, "changed", fields=sorted(now), now=now)
    try:
        thing = runner.run(request, fields, done)
    except Refused as refused:
        return _result(user, n, "failed", _code(refused), fields=_named(refused.data, kind))
    done[n] = thing
    if thing.kind != "personal":
        row.kind, row.thing_id, row.project_id = thing.kind, thing.id, thing.project_id
        row.save(update_fields=["kind", "thing_id", "project_id"])
    shown = _shown(user, thing)
    if runner.is_recorded:
        audit.record(
            CHANGED_WITH_AI,
            actor=user,
            target_id=thing.id,
            target_ref=shown and shown["ref"],
            project_id=thing.project_id,
            after={"keys": sorted(name for name, value in fields.items() if name != "project_id" and value)},
            ai_assisted=True,
        )
    return _result(user, n, "done", thing=shown)


def _is_done(held, n, done):
    """A step of this call that was done, or one done by an earlier Confirm of the same plan."""
    return n in done or RunStep.objects.filter(run=held, n=n).exists()


def _confirmed(action, corrected):
    """The kind and the fields that run. "Create in" can turn a new work item into a personal task and back."""
    kind, fields = action["kind"], {**action["fields"], **corrected}
    if kind in CREATES and "project_id" in corrected:
        kind = "item.create" if corrected["project_id"] else "personal.create"
    if kind != action["kind"]:
        fields = _moved(kind, fields)
    return kind, {name: value for name, value in fields.items() if value is not None}


# The fields of a new work item that a personal task has under another name.
TWINS = {"description": "notes", "target_date": "due_on"}


def _moved(kind, fields):
    """The fields of the other kind of new task. What it has no field for is left behind; the person sees it.

    A name that neither kind knows stays, so that the check refuses it."""
    known = {name for each in CREATES for name in actions.KINDS[each]}
    return _of(kind, fields) | {name: value for name, value in fields.items() if name not in known}


def _of(kind, fields):
    if kind == "personal.create":
        for item_name, own in TWINS.items():
            fields.setdefault(own, fields.get(item_name))
        if state := fields.get("state_id"):
            fields.setdefault("done", State.objects.filter(id=state, group="completed").exists())
        return {name: fields.get(name) for name in actions.KINDS[kind]}
    for item_name, own in TWINS.items():
        fields.setdefault(item_name, fields.get(own))
    if fields.get("done") and not fields.get("state_id"):
        finished = State.objects.filter(project_id=fields["project_id"], group="completed").order_by("sequence")
        fields["state_id"] = next((str(id) for id in finished.values_list("id", flat=True)[:1]), None)
    return {name: fields.get(name) for name in actions.KINDS[kind]}


def call(request, method, path, data=None):
    """The answer of the address, or `Refused`."""
    status, answer = inner.call(request, method, path, data)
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
        case 409 if isinstance(refused.data, dict) and refused.data.get("code") == "type_closed":
            return "type_closed"
    return "not_done"


def _named(data, kind):
    """The fields that a refusal names, as far as the action has them."""
    if not isinstance(data, dict):
        return []
    named = (data.get("details") or {}).get("fields") if "code" in data else data
    names = {PLANE_NAMES.get(name, name) for name in (named if isinstance(named, dict) else ())}
    return sorted(names & actions.KINDS[kind].keys())


def _result(user, n, state, code=None, *, fields=(), thing=None, now=None):
    """A `Result` of `docs/design.md` 11.13: never the answer of the address itself, only a code and its sentence."""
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
    if thing.kind == "personal":
        link = f"/{slug}/profile/{user.id}/personal-tasks"
        return {"kind": "personal", "id": thing.id and str(thing.id), "ref": None, "link": link}
    projects, _ = access.readable(user.id)
    found = Issue.objects.filter(id=thing.id, project__in=projects.filter(archived_at=None)).select_related("project")
    issue = found.first()
    if not issue:
        return None
    ref = f"{issue.project.identifier}-{issue.sequence_id}"
    return {"kind": "item", "id": str(issue.id), "ref": ref, "link": f"/{slug}/browse/{ref}/"}


# The actions


def _paragraphs(text):
    return format_html_join("", "<p>{}</p>", ((line,) for line in text.splitlines()))


def _create_item(request, fields, done):
    project = Project.objects.get(id=fields["project_id"])
    base = f"/api/workspaces/{the_workspace().slug}/projects/{project.id}/"
    sent = {"name": fields["title"]}
    if text := fields.get("description"):
        sent["description_html"] = _paragraphs(text)
    for name in ("state_id", "priority", "start_date", "target_date", "assignee_ids", "label_ids"):
        if name in fields:
            sent[name] = fields[name]
    created = call(request, "POST", f"{base}issues/", sent)
    if cycle := fields.get("cycle_id"):
        call(request, "POST", f"{base}cycles/{cycle}/cycle-issues/", {"issues": [created["id"]]})
    if modules := fields.get("module_ids"):
        call(request, "POST", f"{base}issues/{created['id']}/modules/", {"modules": modules, "removed_modules": []})
    return Thing("item", uuid.UUID(str(created["id"])), project.id)


def _create_personal(request, fields, done):
    created = call(request, "POST", "/api/od/me/personal-tasks/", fields)
    return Thing("personal", uuid.UUID(str(created["id"])))


register("item.create", _create_item, is_recorded=True)
register("personal.create", _create_personal)


# Keeping runs for a day


@jobs.handler(FORGET)
def forget(payload):
    """Deletes the runs older than a day, and comes back when the oldest one left is."""
    Run.objects.filter(created_at__lt=timezone.now() - KEEP).delete()
    oldest = Run.objects.order_by("created_at").values_list("created_at", flat=True).first()
    if oldest:
        jobs.enqueue(FORGET, {}, run_at=oldest + KEEP, dedupe_key=FORGET)
