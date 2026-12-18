# SPDX-License-Identifier: AGPL-3.0-only

"""Making what a template plans: one row in the window that uses it, or the many rows of the table for many (design
11.14, "Creating one, and creating many"; FR-24.30 to FR-24.39).

`start` checks everything and writes the run with one instance per row, or nothing. A run of one row with at most 60
work items is made inside the call; anything larger is the job `templates.run`. `execute` makes the queued instances one
after the other, each in its own transaction and as the person who started the run, planning each again first,
because a label or a member may have gone since the preview. An instance is made whole or not at all.
"""

import json
import math
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import NamedTuple

import crum
from django.db import IntegrityError, transaction
from django.db.models import Count, F
from django.utils import timezone

from orgdesk.core import audit, i18n, jobs, notify
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.job_models import Job
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import plane_create, values
from orgdesk.org import access
from orgdesk.proj.template_models import MadeFrom, Template, TemplateInstance, TemplateRun
from orgdesk.proj.tpl import make, payload, planner, sharing, use
from plane.bgtasks.deletion_task import soft_delete_related_objects
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import (
    Cycle,
    CycleIssue,
    FileAsset,
    Issue,
    IssueActivity,
    IssueComment,
    IssueLink,
    IssueRelation,
    Module,
    ModuleIssue,
)
from plane.utils.host import base_host

INLINE_ITEMS = 60
AT_A_TIME = 2
UNDO_FOR = timedelta(hours=24)
JOB = "templates.run"
JOB_SECONDS = 600
# A job that fails this many times in a row stops the run (design 11.14, "Limits and errors").
STOP_AFTER = 5
SHOWN_FOR = timedelta(days=30)

Run, Instance = TemplateRun.State, TemplateInstance.State
WORKING = (Run.QUEUED, Run.RUNNING)

audit.register_action("template.run", "template", keys=("version", "project_id", "count"))
audit.register_action("template.run_undone", "template", keys=("undone", "kept"))

ASSIGNED, FINISHED = "template.assigned", "template.run_finished"
# For their information, so each can be switched off (FR-14.3).
notify.register_kind(ASSIGNED, about_item=False)
notify.register_kind(FINISHED, about_item=False)


class Change(NamedTuple):
    """What made a row of a run stay when the run was taken back."""

    item_id: object
    by_id: object


class Failed(Exception):
    """One instance cannot be made. `code` and `at` say why and where, `message` in its creator's language."""

    def __init__(self, code, at="", message=""):
        super().__init__(code)
        self.code, self.at, self.message = code, at, message


def start(user, template_id, given, key, *, schedule_id=None):
    """The run of this call, and whether it was started now. The same key again gives the run of the first call,
    whatever the body (FR-24.31). A schedule starts its runs with its ID."""
    if key and (found := TemplateRun.objects.filter(created_by=user, idempotency_key=key).first()):
        return found, False
    if given.get("version") == "draft":
        raise Invalid("invalid_template", {"fields": {"version": "invalid"}}, message_key="templates.invalid_template")
    template = sharing.get_for(user.id, template_id)
    if template.kind == Template.Kind.PROJECT:
        # Making a project needs the one function that Plane's window and the template would share (design 11.14).
        raise Conflict("not_available_yet", message_key="templates.project_runs_later")
    found = use.planned(user, template_id, given)
    wrong = [{"position": position, "problems": one.problems} for position, one in enumerate(found.plans) if not one.ok]
    if wrong:
        raise Invalid("rows_have_problems", {"rows": wrong}, message_key="templates.rows_have_problems")
    if TemplateRun.objects.filter(created_by=user, state__in=WORKING).count() >= AT_A_TIME:
        raise Conflict("run_in_progress", message_key="templates.run_in_progress")
    inline = len(found.plans) == 1 and len(found.plans[0].items) <= INLINE_ITEMS
    try:
        with transaction.atomic():
            run = _write(user, found, given, key, schedule_id)
            if not inline:
                jobs.enqueue(JOB, {"run_id": str(run.id)}, dedupe_key=f"{JOB}:{run.id}")
    except IntegrityError:
        # The same key was sent twice at once: the other call wrote the run.
        return TemplateRun.objects.get(created_by=user, idempotency_key=key), False
    if inline:
        execute(run.id)
        run.refresh_from_db()
    return run, True


def _write(user, found, given, key, schedule_id=None):
    template, version = found.template, found.version
    run = TemplateRun.objects.create(
        template=template,
        version=version,
        template_name_en=template.name_en,
        template_name_ar=template.name_ar,
        version_number=version.number if version else None,
        kind=template.kind,
        created_by=user,
        project=found.target.project,
        place={part: str(value) for part, value in given["target"].items() if part != "project"},
        create_labels=given["create_labels"],
        idempotency_key=key,
        schedule_id=schedule_id,
        total=len(found.plans),
        payload=found.content,
    )
    TemplateInstance.objects.bulk_create(
        TemplateInstance(
            run=run,
            position=position,
            start_on=row.get("start") or use.org_today(),
            values=one.answers,
            project_values={part: str(value) for part, value in row["project"].items() if value},
            label=(one.top or {}).get("title", "")[:255],
        )
        for position, (row, one) in enumerate(zip(found.rows, found.plans, strict=True))
    )
    audit.record(
        "template.run",
        actor=user,
        target_id=template.id,
        project_id=found.target.project.id if found.target.project else None,
        after={
            "version": version.number if version else None,
            "project_id": str(found.target.project.id) if found.target.project else None,
            "count": len(found.plans),
        },
    )
    return run


@jobs.handler(JOB)
def _job(job):
    try:
        ended = execute(job["run_id"], seconds=JOB_SECONDS, by_job=True)
    except Exception:
        # Each instance is whole or absent, so what is made stays made. The job runner tries again, up to a point.
        if _failures(job["run_id"]) + 1 < STOP_AFTER:
            raise
        _stop(job["run_id"])
        return
    if not ended:
        # Ten minutes are up: the rest is a job of its own.
        jobs.enqueue(JOB, job, dedupe_key=f"{JOB}:{job['run_id']}")


def _failures(run_id):
    """How often the job that runs now has failed before."""
    running = Job.objects.filter(kind=JOB, payload={"run_id": str(run_id)}, state=Job.State.RUNNING)
    return running.values_list("attempts", flat=True).first() or 0


def _stop(run_id):
    """Give up: the rows not made yet fail with `stopped`, and the creator is told."""
    run = TemplateRun.objects.filter(id=run_id).select_related("created_by", "project").first()
    if run is None or run.state not in WORKING:
        return
    message = i18n.t("templates.run_error.stopped", i18n.locale_of(run.created_by))
    run.instances.filter(state=Instance.QUEUED).update(
        state=Instance.FAILED, error={"code": "stopped", "at": "", "message": message}, updated_at=timezone.now()
    )
    _finish(run, by_job=True, stopped=True)


def execute(run_id, *, seconds=JOB_SECONDS, by_job=False):
    """Make the queued instances of a run in order. Returns False when the time was up before the last one. The creator
    of a run that a job made is told when it ends, because they are no longer looking at it."""
    run = TemplateRun.objects.filter(id=run_id).select_related("created_by", "project__workspace").first()
    if run is None or run.state not in WORKING:
        return True
    if run.state == Run.QUEUED:
        TemplateRun.objects.filter(id=run.id, state=Run.QUEUED).update(
            state=Run.RUNNING, started_at=timezone.now(), updated_at=timezone.now()
        )
    end = time.monotonic() + seconds
    while _next(run):
        if time.monotonic() > end:
            return False
    _finish(run, by_job=by_job)
    return True


def _next(run):
    """Make the next queued instance; False when none is left."""
    with transaction.atomic():
        instance = run.instances.select_for_update(skip_locked=True).filter(state=Instance.QUEUED).first()
        if instance is None:
            return False
        try:
            with transaction.atomic():
                made, root = _make(run, instance)
        except Failed as failed:
            instance.state = Instance.FAILED
            instance.error = {"code": failed.code, "at": failed.at, "message": failed.message}
        else:
            instance.state, instance.error, instance.made = Instance.DONE, None, made
            instance.root_kind, instance.root_id = root["kind"], root["id"]
        instance.save()
        counter = "done" if instance.state == Instance.DONE else "failed"
        TemplateRun.objects.filter(id=run.id).update(**{counter: F(counter) + 1}, updated_at=timezone.now())
    return True


def _make(run, instance):
    creator = run.created_by
    locale = i18n.locale_of(creator)
    with crum.impersonate(creator):
        here = {PROJECT: run.project_id}
        if not creator.is_active or run.project is None or not access.can(creator.id, PROJECT_ITEMS_WRITE, here):
            raise Failed("creator_cannot", message=i18n.t("templates.run_error.creator_cannot", locale))
        target = planner.Target(creator, run.project, create_labels=run.create_labels, locale=locale)
        row = planner.Row(start=instance.start_on, answers=instance.values, project=instance.project_values)
        plan = planner.plan(run.payload, target, row, today=use.org_today())
        if not plan.ok:
            first = plan.problems[0]
            raise Failed(first["code"], first["at"], first["message"])
        trace = {
            "template_id": run.template_id,
            "template_name_en": run.template_name_en,
            "template_name_ar": run.template_name_ar,
            "version_number": run.version_number,
        }
        try:
            made, root, issues = make.write(plan, target, trace=trace)
            # Rounded up, so that what was written here is never taken for a later change.
            instance.sealed_epoch = math.ceil(timezone.now().timestamp())
        except make.NotWritten as refused:
            raise Failed(refused.code, refused.at, i18n.t("templates.run_error.not_written", locale)) from None
        except Invalid as refused:
            # A custom value that the field refused when it was written.
            raise Failed(refused.code, "", i18n.t("templates.run_error.not_written", locale)) from None
        assigned = Counter(str(person["id"]) for item in plan.items for person in item["assignees"])
        made["assigned"] = dict(assigned)
        plane_create.after_create(issues, run.project.workspace.slug, notify=False, epoch=instance.sealed_epoch)
    return made, {"kind": root["kind"], "id": root["id"]}


def _finish(run, *, by_job=False, stopped=False):
    counts = dict(run.instances.values_list("state").annotate(n=Count("id")))
    done, failed = counts.get(Instance.DONE, 0), counts.get(Instance.FAILED, 0)
    state = Run.DONE if not failed else Run.FAILED if not done else Run.PARTLY
    now = timezone.now()
    ended = TemplateRun.objects.filter(id=run.id, state__in=WORKING).update(
        state=state,
        done=done,
        failed=failed,
        finished_at=now,
        undo_until=now + UNDO_FOR if done else None,
        payload=None,
        updated_at=now,
    )
    if not ended:
        return
    if run.template_id and done:
        Template.objects.filter(id=run.template_id).update(uses=F("uses") + 1, last_used_at=now)
    if run.schedule_id:
        # Imported here: a schedule starts its runs through this module.
        from orgdesk.proj.tpl import schedules

        schedules.ran(run, state)
    with transaction.atomic():
        _tell_assignees(run)
        if by_job:
            _tell_creator(run, done, failed, stopped)


def _tell_assignees(run):
    """One notice per person for what the run gave them, once, also after the failed rows were made again. Not to the
    creator, who did it."""
    fresh = [one for one in run.instances.filter(state=Instance.DONE) if not (one.made or {}).get("told")]
    counts = Counter()
    for instance in fresh:
        counts.update(instance.made.get("assigned") or {})
    counts.pop(str(run.created_by_id), None)
    project = run.project
    for person, count in counts.items():
        notify.send(
            ASSIGNED,
            [person],
            place={"project": project.id},
            title_key="templates.notice.assigned_title",
            text_key="templates.notice.assigned_text",
            params={"who": run.created_by.display_name, "count": count, "project": project.name},
        )
    for instance in fresh:
        instance.made["told"] = True
        instance.save(update_fields=["made", "updated_at"])


def _tell_creator(run, done, failed, stopped):
    run.refresh_from_db(fields=["total"])
    text = "stopped" if stopped else "failed" if failed else "done"
    key = f"templates.notice.finished_text_{text}"
    template = i18n.label(run.template_name_en, run.template_name_ar, i18n.locale_of(run.created_by))
    notify.send(
        FINISHED,
        [run.created_by_id],
        place={"project": run.project_id},
        title_key="templates.notice.finished_title",
        text_key=key,
        params={"template": template, "done": done, "failed": failed, "total": run.total, "project": run.project.name},
    )


def mine(user):
    """The person's runs of the last 30 days, newest first."""
    return TemplateRun.objects.filter(created_by=user, created_at__gte=timezone.now() - SHOWN_FOR).order_by(
        "-created_at"
    )


def shape(run, locale, *, instances=True):
    """A run as the API gives it, to its creator alone."""
    now = timezone.now()
    can_undo = run.state in (Run.DONE, Run.PARTLY) and run.undone_at is None and run.undo_until and run.undo_until > now
    answer = {
        "id": str(run.id),
        "template": {
            "id": str(run.template_id) if run.template_id else None,
            "label": i18n.label(run.template_name_en, run.template_name_ar, locale),
        },
        "version": run.version_number,
        "kind": run.kind,
        "state": run.state,
        "total": run.total,
        "done": run.done,
        "failed": run.failed,
        "can_undo": bool(can_undo),
        "undo_until": run.undo_until.isoformat() if run.undo_until else None,
        "created_at": run.created_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }
    if instances:
        answer["instances"] = [_instance(one, run.created_by_id) for one in run.instances.all()]
    return answer


def _instance(instance, creator_id):
    return {
        "position": instance.position,
        "state": instance.state,
        "label": instance.label,
        "start": instance.start_on.isoformat() if instance.start_on else None,
        "values": instance.values,
        "root": _root(instance, creator_id),
        "error": instance.error and {key: instance.error.get(key) for key in ("code", "message", "at")},
        "kept": _kept(instance, creator_id),
    }


def _kept(instance, creator_id):
    """The work item whose change kept the row, if its creator may still read it, and who changed it."""
    if instance.state != Instance.KEPT:
        return None
    changed, by = (instance.made or {}).get("changed"), instance.kept_by
    return {
        "ref": changed and _ref(changed, creator_id),
        "by": {"id": str(by.id), "display_name": by.display_name} if by else None,
    }


def _ref(item_id, creator_id):
    readable = access.readable(creator_id)[0]
    item = Issue.issue_objects.filter(id=item_id, project__in=readable).values("sequence_id", "project__identifier")
    item = item.first()
    return item and f"{item['project__identifier']}-{item['sequence_id']}"


def _root(instance, creator_id):
    """What the row made at its top, if it is still there and its creator may still read it."""
    if not instance.root_id:
        return None
    readable = access.readable(creator_id)[0]
    if instance.root_kind == "work_item":
        item = (
            Issue.issue_objects.filter(id=instance.root_id, project__in=readable)
            .values("id", "name", "sequence_id", "project_id", "project__identifier")
            .first()
        )
        if item is None:
            return None
        return {
            "kind": "work_item",
            "id": str(item["id"]),
            "ref": f"{item['project__identifier']}-{item['sequence_id']}",
            "name": item["name"],
            "project_id": str(item["project_id"]),
        }
    cycle = Cycle.objects.filter(id=instance.root_id, project__in=readable).values("id", "name", "project_id").first()
    if cycle is None:
        return None
    return {
        "kind": "cycle",
        "id": str(cycle["id"]),
        "ref": None,
        "name": cycle["name"],
        "project_id": str(cycle["project_id"]),
    }


# Taking a run back (FR-24.40)


def undo(user, run_id):
    """Delete what each row of the run made, unless somebody changed it since. A changed row is left whole."""
    found = mine(user).filter(id=run_id).select_related("project").first()
    if found is None:
        raise NotFound()
    project = found.project
    if project is None or not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: project.id}):
        name = project.name if project else ""
        raise Refused("cannot_undo_here", {"name": name}, message_key="templates.cannot_undo_here")
    with transaction.atomic():
        run = TemplateRun.objects.select_for_update().get(id=found.id)
        if run.state not in (Run.DONE, Run.PARTLY) or run.undone_at or run.undo_until <= timezone.now():
            raise Conflict("undo_closed", message_key="templates.undo_closed")
        undone = kept = 0
        gone = []
        for instance in run.instances.select_for_update().filter(state=Instance.DONE):
            change = _changed(instance)
            if change:
                instance.state, instance.kept_by_id = Instance.KEPT, change.by_id
                instance.made["changed"] = change.item_id and str(change.item_id)
                kept += 1
            else:
                gone += _take_back(instance)
                instance.state = Instance.UNDONE
                undone += 1
            instance.save(update_fields=["state", "kept_by", "made", "updated_at"])
        now = timezone.now()
        run.state, run.undone_at = Run.UNDONE, now
        run.save(update_fields=["state", "undone_at", "updated_at"])
        audit.record(
            "template.run_undone",
            actor=user,
            target_id=run.template_id,
            project_id=project.id,
            after={"undone": undone, "kept": kept},
        )
        transaction.on_commit(partial(_tell_plane_deleted, gone, str(user.id), str(project.id)), robust=True)
    run.refresh_from_db()
    return run


def _changed(instance):
    """Whether anybody changed what the row made since it was made: the work item that changed, and who changed it,
    where that is known."""
    made = instance.made or {}
    issues, cycles, modules = made.get("issues", []), made.get("cycles", []), made.get("modules", [])
    sealed = datetime.fromtimestamp(instance.sealed_epoch or 0, UTC)
    for model, ids in ((Issue, issues), (Cycle, cycles), (Module, modules)):
        if model.objects.filter(id__in=ids).count() != len(ids):
            return Change(None, None)
    checks = (
        (IssueActivity.objects.filter(issue_id__in=issues, epoch__gt=instance.sealed_epoch or 0), "issue_id"),
        (IssueComment.objects.filter(issue_id__in=issues), "issue_id"),
        (IssueLink.objects.filter(issue_id__in=issues), "issue_id"),
        (FileAsset.objects.filter(issue_id__in=issues), "issue_id"),
        (Issue.objects.filter(parent_id__in=issues).exclude(id__in=issues), "parent_id"),
        (CycleIssue.objects.filter(cycle_id__in=cycles).exclude(issue_id__in=issues), "issue_id"),
        (ModuleIssue.objects.filter(module_id__in=modules).exclude(issue_id__in=issues), "issue_id"),
    )
    for query, item in checks:
        row = query.order_by("created_at").first()
        if row is not None:
            return Change(getattr(row, item), getattr(row, "actor_id", None) or row.created_by_id)
    written = values.changed_since(issues, sealed)
    return written and Change(written, None)


def _take_back(instance):
    """Soft-delete what the row made, as a person's delete does, and return the work items that went."""
    made = instance.made or {}
    issues = list(Issue.objects.filter(id__in=made.get("issues", [])).values_list("id", flat=True))
    now = timezone.now()
    for model, ids in (
        (IssueRelation, made.get("relations", [])),
        (Issue, issues),
        (Cycle, made.get("cycles", [])),
        (Module, made.get("modules", [])),
    ):
        model.objects.filter(id__in=ids).update(deleted_at=now)
        name = model._meta.model_name
        for id in ids:
            transaction.on_commit(partial(soft_delete_related_objects.delay, "db", name, str(id)), robust=True)
    MadeFrom.objects.filter(issue_id__in=issues).delete()
    MadeFrom.objects.filter(cycle_id__in=made.get("cycles", [])).delete()
    return [str(id) for id in issues]


def _tell_plane_deleted(issues, actor, project_id):
    origin, epoch = base_host(None, is_app=True), int(timezone.now().timestamp())
    for issue_id in issues:
        issue_activity.delay(
            type="issue.activity.deleted",
            requested_data=json.dumps({"issue_id": issue_id}),
            actor_id=actor,
            issue_id=issue_id,
            project_id=project_id,
            current_instance={},
            epoch=epoch,
            notification=False,
            origin=origin,
            subscriber=False,
        )


# Making the failed rows again (FR-24.39)


def retry(user, run_id, given):
    """Make the failed rows of a run again, with the answers corrected."""
    run = mine(user).filter(id=run_id).select_related("project", "version").first()
    if run is None:
        raise NotFound()
    if run.state not in (Run.PARTLY, Run.FAILED) or run.undone_at:
        raise Conflict("nothing_to_retry", message_key="templates.nothing_to_retry")
    failed = {one.position: one for one in run.instances.filter(state=Instance.FAILED)}
    wanted = given["rows"]
    positions = [row["position"] for row in wanted]
    if len(set(positions)) != len(positions) or not set(positions) <= set(failed):
        raise Invalid("invalid_template", {"fields": {"rows": "invalid"}}, message_key="templates.invalid_template")
    if run.version is None:
        raise Conflict("template_gone", message_key="templates.template_gone")
    content = payload.upgrade(run.version.payload)
    if run.project is None or not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: run.project_id}):
        raise Refused(
            "cannot_create_here",
            {"name": run.project.name if run.project else ""},
            message_key="templates.cannot_create_here",
        )
    target = planner.Target(user, run.project, create_labels=run.create_labels, locale=i18n.current_locale())
    today = use.org_today()
    typed = given["cells"] == "text"
    people = use.people_of_workspace() if typed else None
    plans = {
        row["position"]: planner.plan(
            content,
            target,
            planner.Row(start=row.get("start") or failed[row["position"]].start_on, answers=row["values"]),
            today=today,
            typed=typed,
            people=people,
        )
        for row in wanted
    }
    wrong = [{"position": position, "problems": one.problems} for position, one in plans.items() if not one.ok]
    if wrong:
        raise Invalid("rows_have_problems", {"rows": wrong}, message_key="templates.rows_have_problems")
    inline = len(plans) == 1 and len(next(iter(plans.values())).items) <= INLINE_ITEMS
    with transaction.atomic():
        run = TemplateRun.objects.select_for_update().get(id=run.id)
        still = {one.position: one for one in run.instances.select_for_update().filter(position__in=positions)}
        if run.state not in (Run.PARTLY, Run.FAILED) or any(one.state != Instance.FAILED for one in still.values()):
            raise Conflict("nothing_to_retry", message_key="templates.nothing_to_retry")
        for row in wanted:
            instance, plan = still[row["position"]], plans[row["position"]]
            instance.state, instance.error, instance.values = Instance.QUEUED, None, plan.answers
            instance.start_on = row.get("start") or instance.start_on
            instance.label = (plan.top or {}).get("title", "")[:255]
            instance.save(update_fields=["state", "error", "values", "start_on", "label", "updated_at"])
        run.state, run.payload, run.finished_at = Run.QUEUED, content, None
        run.failed -= len(wanted)
        run.save(update_fields=["state", "payload", "finished_at", "failed", "updated_at"])
        if not inline:
            jobs.enqueue(JOB, {"run_id": str(run.id)}, dedupe_key=f"{JOB}:{run.id}")
    if inline:
        execute(run.id)
    run.refresh_from_db()
    return run
