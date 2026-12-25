# SPDX-License-Identifier: AGPL-3.0-only

"""Making what a template plans: one row in the window that uses it, or the many rows of the table for many (design
11.14, "Creating one, and creating many").

`start` checks everything and writes the run with one instance per row, or nothing. A run of one row with at most 60
work items is made inside the call; anything larger is the job `templates.run`. `execute` makes the queued instances one
after the other, each in its own transaction and as the person who started the run, planning each again first,
because a label or a member may have gone since the preview. An instance is made whole or not at all.
"""

import math
import time
from collections import Counter
from datetime import datetime, timedelta
from functools import partial
from hashlib import sha256
from typing import NamedTuple
from uuid import UUID

import crum
from django.db import IntegrityError, transaction
from django.db.models import Count, F
from django.utils import timezone

from projectzero.core import audit, i18n, jobs, notify
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.job_models import Job
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE
from projectzero.items import formulas, labels, plane_create, second_names, values
from projectzero.items.field_models import Field, FieldOption, ItemType
from projectzero.items.status_models import ProjectStatusSet
from projectzero.items.team_work_models import TeamWork
from projectzero.org import access, audience, changes, grants, projects, roles
from projectzero.org.models import Folder, Grant, ProjectPlace
from projectzero.org.workspace import the_workspace
from projectzero.proj.template_models import MadeFrom, Template, TemplateInstance, TemplateRun
from projectzero.proj.time_models import TimeEntry
from projectzero.proj.tpl import make, payload, planner, project_part, use
from plane.bgtasks.deletion_task import soft_delete_related_objects
from plane.db.models import (
    Cycle,
    CycleIssue,
    DraftIssue,
    Estimate,
    EstimatePoint,
    FileAsset,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueLabel,
    IssueComment,
    IssueReaction,
    IssueLink,
    IssueRelation,
    IssueView,
    Label,
    Module,
    ModuleIssue,
    Project,
    ProjectMember,
    ProjectMemberInvite,
    ProjectPage,
    State,
)

INLINE_ITEMS = 60
AT_A_TIME = 2
UNDO_FOR = timedelta(hours=24)
JOB = "templates.run"
JOB_SECONDS = 600
# A job that fails this many times in a row stops the run ("Limits and errors").
STOP_AFTER = 5
SHOWN_FOR = timedelta(days=30)

Run, Instance = TemplateRun.State, TemplateInstance.State
WORKING = (Run.QUEUED, Run.RUNNING)

audit.register_action("template.run", "template", keys=("version", "project_id", "count"))
audit.register_action("template.run_undone", "template", keys=("undone", "kept"))

ASSIGNED, FINISHED = "template.assigned", "template.run_finished"
# For their information, so each can be switched off.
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


def start(user, template_id, given, key, *, schedule_id=None, calendar=None):
    """The run of this call, and whether it was started now. The same key again gives the run of the first call,
    whatever the body. A schedule starts its runs with its ID."""
    if key and (found := TemplateRun.objects.filter(created_by=user, idempotency_key=key).first()):
        return found, False
    if given.get("version") == "draft":
        raise Invalid("invalid_template", {"fields": {"version": "invalid"}}, message_key="templates.invalid_template")
    if calendar is None:
        calendar = formulas.working_calendar()
    found = use.planned(user, template_id, given, calendar=calendar)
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
                jobs.enqueue(JOB, {"run_id": str(run.id)}, dedupe_key=f"{JOB}:{run.id}", private=True)
    except IntegrityError:
        # Return the winning run only for a real race on the same creator and key.
        if key and (existing := TemplateRun.objects.filter(created_by=user, idempotency_key=key).first()):
            return existing, False
        raise
    if inline:
        execute(run.id, calendar=calendar)
        run.refresh_from_db()
    return run, True


def _project_values(row):
    """Keep nested icons and explicit clears when planning again in the worker or retrying a row."""
    return {key: str(value) if isinstance(value, UUID) else value for key, value in row["project"].items()}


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
            project_values=_project_values(row),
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
        jobs.enqueue(JOB, job, dedupe_key=f"{JOB}:{job['run_id']}", private=True)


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


def execute(run_id, *, seconds=JOB_SECONDS, by_job=False, calendar=None):
    """Make the queued instances of a run in order. Returns False when the time was up before the last one. The creator
    of a run that a job made is told when it ends, because they are no longer looking at it."""
    run = TemplateRun.objects.filter(id=run_id).select_related("created_by", "project__workspace").first()
    if run is None or run.state not in WORKING:
        return True
    if run.state == Run.QUEUED:
        TemplateRun.objects.filter(id=run.id, state=Run.QUEUED).update(
            state=Run.RUNNING, started_at=timezone.now(), updated_at=timezone.now()
        )
    if calendar is None:
        calendar = formulas.working_calendar()
    plan_row = partial(planner.plan, today=use.org_today(), calendar=calendar)
    end = time.monotonic() + seconds
    while _next(run, plan_row):
        if time.monotonic() > end:
            return False
    _finish(run, by_job=by_job)
    return True


def _next(run, plan_row):
    """Make the next queued instance; False when none is left."""
    with transaction.atomic():
        instance = run.instances.select_for_update(skip_locked=True).filter(state=Instance.QUEUED).first()
        if instance is None:
            return False
        try:
            with transaction.atomic():
                made, root = _make(run, instance, plan_row)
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


def _make(run, instance, plan_row):
    if run.kind == Template.Kind.PROJECT:
        return _make_project(run, instance, plan_row)
    creator = run.created_by
    locale = i18n.locale_of(creator)
    with crum.impersonate(creator):
        here = {PROJECT: run.project_id}
        if not creator.is_active or run.project is None or not access.can(creator.id, PROJECT_ITEMS_WRITE, here):
            raise Failed("creator_cannot", message=i18n.t("templates.run_error.creator_cannot", locale))
        target = planner.Target(creator, run.project, create_labels=run.create_labels, locale=locale)
        row = planner.Row(start=instance.start_on, answers=instance.values, project=instance.project_values)
        plan = plan_row(run.payload, target, row)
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
        made["seals"] = _seals(made)
        plane_create.after_create(issues, run.project.workspace.slug, notify=False, epoch=instance.sealed_epoch)
    return made, {"kind": root["kind"], "id": root["id"]}


def _make_project(run, instance, plan_row):
    """One row of a Project template: the project or list in its place, with its states, labels, views and members,
    then its work as in an existing project. All of it is one transaction, so a refused part leaves no project."""
    creator = run.created_by
    locale = i18n.locale_of(creator)
    with crum.impersonate(creator):
        try:
            if not creator.is_active:
                raise Refused()
            target = use.target_of(creator, run, _where(run), create_labels=True, content=run.payload)
        except (NotFound, Refused):
            raise Failed("creator_cannot", message=i18n.t("templates.run_error.cannot_add_project", locale)) from None
        row = planner.Row(start=instance.start_on, answers=instance.values, project=instance.project_values)
        first = plan_row(run.payload, target, row)
        if not first.ok:
            raise Failed(first.problems[0]["code"], first.problems[0]["at"], first.problems[0]["message"])
        try:
            project = _new_project(creator, target.place, first)
            content = project_part.install(creator, project, run.payload)
            _views(creator, project, content["project"].get("views", []))
        except (Invalid, Conflict, NotFound, Refused, IntegrityError) as refused:
            raise Failed("project_not_made", "project", i18n.t("templates.run_error.not_written", locale)) from refused
        # Now as an existing project: its states, labels and members are those just made.
        here = planner.Target(creator, project, create_labels=True, locale=locale)
        plan = plan_row(content, here, row)
        if not plan.ok:
            raise Failed(plan.problems[0]["code"], plan.problems[0]["at"], plan.problems[0]["message"])
        trace = {
            "template_id": run.template_id,
            "template_name_en": run.template_name_en,
            "template_name_ar": run.template_name_ar,
            "version_number": run.version_number,
        }
        try:
            made, root, issues = make.write(plan, here, trace=trace, new_project=True)
            instance.sealed_epoch = math.ceil(timezone.now().timestamp())
        except make.NotWritten as refused:
            raise Failed(refused.code, refused.at, i18n.t("templates.run_error.not_written", locale)) from None
        except Invalid as refused:
            raise Failed(refused.code, "", i18n.t("templates.run_error.not_written", locale)) from None
        made["project"] = str(project.id)
        made["projects"] = [str(project.id)]
        for model, key in ((Grant, "grants"), (IssueView, "views"), (Label, "labels")):
            made[key] = [str(pk) for pk in model.objects.filter(project=project).values_list("pk", flat=True)]
        made["inventory"] = _inventory(project)
        made["seals"] = _seals(made)
        made["sealed_at"] = timezone.now().isoformat()
        made["assigned"] = dict(Counter(str(person["id"]) for item in plan.items for person in item["assignees"]))
        plane_create.after_create(issues, project.workspace.slug, notify=False, epoch=instance.sealed_epoch)
    return made, root


def _where(run):
    """Where the run makes its projects, as the call that started it gave it."""
    return use.valid(use.Where, run.place or {})


# What a template switches on in a new project, as Plane's project names it.
FEATURES = {
    "cycles": "cycle_view",
    "modules": "module_view",
    "views": "issue_views_view",
    "pages": "page_view",
    "intake": "intake_view",
    "time_tracking": "is_time_tracking_enabled",
}


def _new_project(creator, place, plan):
    """The project of one row, made as Plane's New project window makes it, with those the row names as members."""
    new = plan.project
    data = {
        "name": new["name"],
        "identifier": new["identifier"],
        "description": new["description"] or "",
        "project_lead": new["lead"],
        **{key: new[key] for key in ("logo_props", "cover_image") if key in new},
    }
    data |= {FEATURES[key]: value for key, value in new["features"].items() if key in FEATURES}
    folder = Folder.objects.filter(id=place.folder_id).first() if place.folder_id else None
    where = {"department": place.department_id, "folder": place.folder_id, "kind": place.kind}
    workspace = the_workspace()
    # A creator can attach one of their own fresh uploads. Lock it until the whole row succeeds.
    cover = None
    if new.get("cover_image_asset"):
        cover = (
            FileAsset.objects.select_for_update()
            .filter(
                pk=new["cover_image_asset"],
                workspace=workspace,
                created_by=creator,
                entity_type=FileAsset.EntityTypeContext.PROJECT_COVER,
                project_id__isnull=True,
                is_uploaded=True,
                is_deleted=False,
                is_archived=False,
            )
            .first()
        )
        if cover is None:
            raise Failed(
                "project_not_made",
                "project.cover_image_asset",
                i18n.t("templates.run_error.not_written", i18n.locale_of(creator)),
            )
        data["cover_image_asset"] = cover.id
    try:
        with changes.change(creator) as ch:
            project = projects.create(
                ch,
                workspace,
                data,
                kind=place.kind,
                department_id=place.department_id,
                folder=folder,
                states=None if new["status_set"] else new["states"],
                status_set=(new["status_set"] or {}).get("id"),
                where={key: value and str(value) for key, value in where.items()},
            )
            if cover is not None:
                cover.project = project
                cover.save(update_fields=["project"])
            # Editors, as the people chosen in the template; the lead manages it already.
            for person in plan.adds_members:
                if person["id"] != new["lead"]:
                    only_them = audience.make([{"kind": "person", "id": person["id"]}])
                    grants.give(ch, roles.builtin("editor"), only_them, {PROJECT: project.id})
    except projects.NotMade as refused:
        message = i18n.t("templates.run_error.not_written", i18n.locale_of(creator))
        raise Failed("project_not_made", "project", message) from refused
    if estimate := new.get("estimate"):
        # As Plane's estimate settings make one: its points numbered from 0, in their order.
        made = Estimate.objects.create(project=project, name=estimate["name"], type=estimate["type"], last_used=True)
        EstimatePoint.objects.bulk_create(
            EstimatePoint(project=project, workspace=project.workspace, estimate=made, key=key, value=value)
            for key, value in enumerate(estimate["points"])
        )
        project.estimate = made
        project.save(update_fields=["estimate"])
    seen = set()
    for label in new["labels"]:
        name = (label.get("name") or "").strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            if labels.matching_copy(project, name) or (
                label.get("name_ar") and labels.matching_copy(project, label["name_ar"].strip())
            ):
                continue
            made = Label.objects.create(project=project, name=name, color=label.get("color") or "")
            if (label.get("name_ar") or "").strip():
                second_names.put(made, label["name_ar"].strip())
    return project


def _views(creator, project, views):
    for view in views:
        parts = ("filters", "display_filters", "display_properties", "rich_filters")
        IssueView.objects.create(
            project=project,
            workspace=project.workspace,
            name=view["name"].strip(),
            description=view.get("description") or "",
            # Private to its creator, as a view a person makes is until they share it.
            access=1 if view.get("public") is True else 0,
            owned_by=creator,
            **{part: view[part] for part in parts if isinstance(view.get(part), dict)},
        )


def _finish(run, *, by_job=False, stopped=False):
    counts = dict(run.instances.order_by().values_list("state").annotate(n=Count("id")))
    # A second worker can skip a locked row. Leave finalization to the worker
    # holding that row so it still has a payload and can publish the right totals.
    if counts.get(Instance.QUEUED):
        return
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
        from projectzero.proj.tpl import schedules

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
        # A Project template makes a project in each row.
        project_id = str(run.project_id or instance.root_id)
        for person, count in (instance.made.get("assigned") or {}).items():
            if person != str(run.created_by_id):
                counts[project_id, person] += count
    names = dict(Project.objects.filter(id__in={project for project, _ in counts}).values_list("id", "name"))
    for (project_id, person), count in counts.items():
        notify.send(
            ASSIGNED,
            [person],
            place={"project": project_id},
            title_key="templates.notice.assigned_title",
            text_key="templates.notice.assigned_text",
            params={"who": run.created_by.display_name, "count": count, "project": names.get(UUID(project_id), "")},
        )
    for instance in fresh:
        instance.made["told"] = True
        instance.save(update_fields=["made", "updated_at"])


def _tell_creator(run, done, failed, stopped):
    run.refresh_from_db(fields=["total"])
    text = "stopped" if stopped else "failed" if failed else "done"
    key = f"templates.notice.finished_text_{text}"
    template = i18n.label(run.template_name_en, run.template_name_ar, i18n.locale_of(run.created_by))
    params = {"template": template, "done": done, "failed": failed, "total": run.total}
    if run.project is None:
        # New projects, each in its row: the notice is about the run, which the creator opens from their runs.
        notify.send(
            FINISHED,
            [run.created_by_id],
            place=None,
            open={"type": "template_run", "id": str(run.id)},
            title_key="templates.notice.finished_projects_title",
            text_key=key,
            params=params,
        )
        return
    notify.send(
        FINISHED,
        [run.created_by_id],
        place={"project": run.project_id},
        open={"type": "template_run", "id": str(run.id)},
        title_key="templates.notice.finished_title",
        text_key=key,
        params=params | {"project": run.project.name},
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
        # The creator keeps their own answers. Name a destination only while they can still see it.
        project = (
            access.readable(run.created_by_id)[0].filter(id=run.project_id).values("id", "name").first()
            if run.project_id
            else None
        )
        answer["project"] = {"id": str(project["id"]), "name": project["name"]} if project else None
        rows = list(run.instances.select_related("kept_by").order_by("position"))
        answer["item_count"] = sum(
            len((one.made or {}).get("issues", [])) for one in rows if one.state == Instance.DONE
        )
        answer["instances"] = [_instance(one, run.created_by_id) for one in rows]
    return answer


def _instance(instance, creator_id):
    return {
        "position": instance.position,
        "state": instance.state,
        "label": instance.label,
        "start": instance.start_on.isoformat() if instance.start_on else None,
        "values": instance.values,
        "project": instance.project_values,
        "root": _root(instance, creator_id),
        "error": instance.error and {key: instance.error.get(key) for key in ("code", "message", "at")},
        "kept": _kept(instance, creator_id),
    }


def _kept(instance, creator_id):
    """The work item whose change kept the row, if its creator may still read it, and who changed it."""
    if instance.state != Instance.KEPT:
        return None
    changed, by = (instance.made or {}).get("changed"), instance.kept_by
    ref = changed and _ref(changed, creator_id)
    return {
        "ref": ref,
        "by": {"id": str(by.id), "display_name": by.display_name} if ref and by else None,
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
    if instance.root_kind == "project":
        project = readable.filter(id=instance.root_id).values("id", "name", "identifier").first()
        if project is None:
            return None
        return {
            "kind": "project",
            "id": str(project["id"]),
            "ref": project["identifier"],
            "name": project["name"],
            "project_id": str(project["id"]),
        }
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


# Taking a run back


def undo(user, run_id):
    """Delete what each row of the run made, unless somebody changed it since. A changed row is left whole."""
    found = mine(user).filter(id=run_id).select_related("project").first()
    if found is None:
        raise NotFound()
    project = found.project
    # A row of a Project template made its own project, which is checked with the row.
    new_projects = found.kind == Template.Kind.PROJECT
    if not new_projects and (project is None or not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: project.id})):
        name = project.name if project else ""
        raise Refused("cannot_undo_here", {"name": name}, message_key="templates.cannot_undo_here")
    with transaction.atomic():
        run = TemplateRun.objects.select_for_update().get(id=found.id)
        if run.undone_at:
            return run
        if run.state not in (Run.DONE, Run.PARTLY) or not run.undo_until or run.undo_until <= timezone.now():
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
        if not kept:
            run.state = Run.UNDONE
        run.undone_at = now
        run.save(update_fields=["state", "undone_at", "updated_at"])
        audit.record(
            "template.run_undone",
            actor=user,
            target_id=run.template_id,
            project_id=project.id if project else None,
            after={"undone": undone, "kept": kept},
        )
        if not new_projects:
            # A deleted project takes its work items with it, as Plane's own delete does.
            plane_create.after_delete(gone, user.id, project.id)
    run.refresh_from_db()
    return run


def _changed(instance):
    """Whether anybody changed what the row made since it was made: the work item that changed, and who changed it,
    where that is known."""
    made = instance.made or {}
    issues, cycles, modules = made.get("issues", []), made.get("cycles", []), made.get("modules", [])
    # The integer epoch belongs to Plane's asynchronous creation history. The run may also be updated later
    # to record delivery of notices. Neither timestamp is precise enough to protect same-second changes.
    sealed = datetime.fromisoformat(made["sealed_at"]) if made.get("sealed_at") else instance.updated_at
    if made.get("projects") and (change := _project_changed(instance, made, sealed)):
        return change
    for model, ids in ((Issue, issues), (Cycle, cycles), (Module, modules)):
        if model.objects.filter(id__in=ids).count() != len(ids):
            return Change(None, None)
    # The creation task supplies sealed_epoch to the history writer. Check the
    # work item too: edits in that same second may have no later history yet.
    seals = made.get("seals", {})
    edited = [id for id, seal in _seals(made).items() if seals.get(id) != seal]
    if edited:
        return Change(UUID(edited[0]), Issue.objects.values_list("updated_by_id", flat=True).get(id=edited[0]))
    timed = TimeEntry.objects.filter(issue_id__in=issues).values_list("issue_id", flat=True).first()
    if timed:
        # Protect the work without exposing a private timer or its owner.
        return Change(timed, None)
    named = next((item for by, item in values.pointing_at(issues) if str(by) not in issues), None)
    if named:
        # A relation field elsewhere, or an answer of a client. Whose it is may be private.
        return Change(named, None)
    relations = IssueRelation.objects.exclude(id__in=made.get("relations", []))
    checks = (
        (IssueReaction.objects.filter(issue_id__in=issues), "issue_id"),
        (relations.filter(issue_id__in=issues), "issue_id"),
        (relations.filter(related_issue_id__in=issues), "related_issue_id"),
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


def _seals(made):
    return {str(id): seal for id, seal in plane_create.seals(made.get("issues", [])).items()}


def _project_changed(instance, made, sealed):
    """Whether the new project of a row is gone, its creator no longer manages it, or anybody added to it or changed
    its settings since it was made."""
    [project_id] = made["projects"]
    project = Project.objects.select_for_update().filter(id=project_id).first()
    creator_id = instance.run.created_by_id
    if project is None or not access.can(creator_id, PROJECT_MANAGE, {PROJECT: project.id}):
        return Change(None, None)
    if project.updated_at > sealed:
        return Change(None, project.updated_by_id)
    issues = set(made.get("issues", []))
    added = Issue.all_objects.filter(project=project).exclude(id__in=issues).order_by("created_at").first()
    if added is not None:
        return Change(added.id, added.created_by_id)
    for model, ids in ((Cycle, "cycles"), (Module, "modules"), (IssueView, None), (Label, "labels")):
        query = model.all_objects.filter(project=project, created_at__gt=sealed)
        if ids:
            query = query.exclude(id__in=made.get(ids, []))
        row = query.order_by("created_at").first()
        if row is not None:
            return Change(None, row.created_by_id)
    given = Grant.objects.filter(project=project, created_at__gt=sealed).order_by("created_at").first()
    if given:
        return Change(None, given.created_by_id)
    if made.get("inventory") and made["inventory"] != _inventory(project):
        return Change(None, None)
    history = IssueActivity.objects.filter(issue_id__in=issues).exclude(actor_id=creator_id).first()
    return history and Change(history.issue_id, history.actor_id)


def _inventory(project):
    """Detect edits, removals and additions, including revocations and drafts, without retaining private content."""
    digest = sha256()

    def include(query, *columns):
        digest.update(query.model._meta.label.encode())
        for row in query.order_by("pk").values_list("pk", *columns):
            digest.update(str(row).encode())

    for model in (
        Cycle,
        Module,
        Label,
        IssueView,
        State,
        Estimate,
        EstimatePoint,
        Field,
        ItemType,
        ProjectPage,
        ProjectMemberInvite,
        DraftIssue,
        FileAsset,
        IssueAssignee,
        IssueLabel,
        CycleIssue,
        ModuleIssue,
    ):
        include(model.objects.filter(project=project), "updated_at")
    include(FieldOption.objects.filter(field__project=project), "updated_at")
    include(ProjectStatusSet.objects.filter(project=project), "set_id")
    include(ProjectPlace.objects.filter(project=project), "department_id", "folder_id", "kind")
    include(Grant.objects.filter(project=project), "role_id", "audience_id", "revoked_at")
    # A member's personal display preferences do not change project membership.
    include(ProjectMember.objects.filter(project=project), "member_id", "role", "is_active")
    include(TeamWork.objects.filter(issue__project=project), "team_id", "given_at")
    return digest.hexdigest()


def _take_back(instance):
    """Soft-delete what the row made, as a person's delete does, and return the work items that went."""
    made = instance.made or {}
    issues = list(Issue.objects.filter(id__in=made.get("issues", [])).values_list("id", flat=True))
    now = timezone.now()
    for model, ids in (
        (IssueRelation, made.get("relations", [])),
        (IssueView, made.get("views", [])),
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
    for project_id in made.get("projects", []):
        # As Plane's own delete of a project: the rest goes with it in the background.
        Project.objects.filter(id=project_id).update(deleted_at=now)
        transaction.on_commit(partial(soft_delete_related_objects.delay, "db", "project", project_id), robust=True)
        MadeFrom.objects.filter(project_id=project_id).delete()
    return [str(id) for id in issues]


# Making the failed rows again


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
    if run.kind == Template.Kind.PROJECT:
        target = use.target_of(user, run, _where(run), create_labels=True, content=content)
    elif run.project is None or not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: run.project_id}):
        raise Refused(
            "cannot_create_here",
            {"name": run.project.name if run.project else ""},
            message_key="templates.cannot_create_here",
        )
    else:
        target = planner.Target(user, run.project, create_labels=run.create_labels, locale=i18n.current_locale())
    today = use.org_today()
    calendar = formulas.working_calendar()
    typed = given["cells"] == "text"
    people = use.people_of_workspace() if typed else None
    plans = {
        row["position"]: planner.plan(
            content,
            target,
            planner.Row(
                start=row.get("start") or failed[row["position"]].start_on,
                answers=row["values"],
                project=row["project"] or failed[row["position"]].project_values,
            ),
            today=today,
            calendar=calendar,
            typed=typed,
            people=people,
        )
        for row in wanted
    }
    for row in wanted:
        plans[row["position"]].problems.extend(row.get("cell_problems", []))
    if run.kind == Template.Kind.PROJECT:
        planner.taken_twice(list(plans.values()), target.locale)
    elif run.kind == Template.Kind.CYCLE:
        planner.check_cycle_rows(list(plans.values()), target.locale)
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
            if row["project"]:
                instance.project_values = _project_values(row)
            instance.label = (plan.top or {}).get("title", "")[:255]
            instance.save(
                update_fields=["state", "error", "values", "start_on", "project_values", "label", "updated_at"]
            )
        run.state, run.payload, run.finished_at = Run.QUEUED, content, None
        run.failed -= len(wanted)
        run.save(update_fields=["state", "payload", "finished_at", "failed", "updated_at"])
        if not inline:
            jobs.enqueue(JOB, {"run_id": str(run.id)}, dedupe_key=f"{JOB}:{run.id}", private=True)
    if inline:
        execute(run.id, calendar=calendar)
    run.refresh_from_db()
    return run
