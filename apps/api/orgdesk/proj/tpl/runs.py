# SPDX-License-Identifier: AGPL-3.0-only

"""Making what a template plans: one row in the window that uses it, or the many rows of the table for many (design
11.14, "Creating one, and creating many"; FR-24.30 to FR-24.39).

`start` checks everything and writes the run with one instance per row, or nothing. A run of one row with at most 60
work items is made inside the call; anything larger is the job `templates.run`. `execute` makes the queued instances one
after the other, each in its own transaction and as the person who started the run, planning each again first,
because a label or a member may have gone since the preview. An instance is made whole or not at all.
"""

import time
from datetime import timedelta

import crum
from django.db import IntegrityError, transaction
from django.db.models import Count, F
from django.utils import timezone

from orgdesk.core import audit, i18n, jobs
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import plane_create
from orgdesk.org import access
from orgdesk.proj.template_models import Template, TemplateInstance, TemplateRun
from orgdesk.proj.tpl import make, planner, sharing, use
from plane.db.models import Cycle, Issue

INLINE_ITEMS = 60
AT_A_TIME = 2
UNDO_FOR = timedelta(hours=24)
JOB = "templates.run"
JOB_SECONDS = 600
SHOWN_FOR = timedelta(days=30)

Run, Instance = TemplateRun.State, TemplateInstance.State
WORKING = (Run.QUEUED, Run.RUNNING)

audit.register_action("template.run", "template", keys=("version", "project_id", "count"))


class Failed(Exception):
    """One instance cannot be made. `code` and `at` say why and where, `message` in its creator's language."""

    def __init__(self, code, at="", message=""):
        super().__init__(code)
        self.code, self.at, self.message = code, at, message


def start(user, template_id, given, key):
    """The run of this call, and whether it was started now. The same key again gives the run of the first call,
    whatever the body (FR-24.31)."""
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
            run = _write(user, found, given, key)
            if not inline:
                jobs.enqueue(JOB, {"run_id": str(run.id)}, dedupe_key=f"{JOB}:{run.id}")
    except IntegrityError:
        # The same key was sent twice at once: the other call wrote the run.
        return TemplateRun.objects.get(created_by=user, idempotency_key=key), False
    if inline:
        execute(run.id)
        run.refresh_from_db()
    return run, True


def _write(user, found, given, key):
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
    if not execute(job["run_id"], seconds=JOB_SECONDS):
        # Ten minutes are up: the rest is a job of its own.
        jobs.enqueue(JOB, job, dedupe_key=f"{JOB}:{job['run_id']}")


def execute(run_id, *, seconds=JOB_SECONDS):
    """Make the queued instances of a run in order. Returns False when the time was up before the last one."""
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
    _finish(run)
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
            instance.sealed_epoch = int(timezone.now().timestamp())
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
        except make.NotWritten as refused:
            raise Failed(refused.code, refused.at, i18n.t("templates.run_error.not_written", locale)) from None
        except Invalid as refused:
            # A custom value that the field refused when it was written.
            raise Failed(refused.code, "", i18n.t("templates.run_error.not_written", locale)) from None
        plane_create.after_create(issues, run.project.workspace.slug, notify=False)
    return made, {"kind": root["kind"], "id": root["id"]}


def _finish(run):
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
    if ended and run.template_id and done:
        Template.objects.filter(id=run.template_id).update(uses=F("uses") + 1, last_used_at=now)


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
        "root": _root(instance, creator_id),
        "error": instance.error and {key: instance.error.get(key) for key in ("code", "message", "at")},
        "kept": None,
    }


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
