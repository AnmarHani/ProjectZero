# SPDX-License-Identifier: AGPL-3.0-only

"""One import, from its file to its work items and back.

`begin` keeps the file, `review` says what it would become, `start` lets the job `items.import` make it, and `undo`
lets the job `items.import_undo` delete what nobody changed since. A day after its end the file, the problems and the
trace of the rows go.

The work items are made in batches as Plane's own window makes them, as the person who imports. A batch is one
transaction, and a row that is refused does not take the others with it.
"""

import logging
import math
import time
from collections import defaultdict
from datetime import timedelta
from functools import partial
from itertools import batched

import crum
from django.core.files.base import ContentFile
from django.db import OperationalError, transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from openpyxl.utils import get_column_letter

from projectzero.core import audit, i18n, jobs, notify, sheets
from projectzero.core.errors import Conflict, Invalid, NotFound, PzError
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items import changes, effort, plane_create, values
from projectzero.items.import_models import TaskImport, TaskImportRow
from projectzero.items.imports import offer as offers, plan as plans
from projectzero.org import access, service_accounts
from projectzero.proj.time_models import TimeEntry
from plane.bgtasks.deletion_task import soft_delete_related_objects
from plane.db.models import (
    CycleIssue,
    FileAsset,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueComment,
    IssueLink,
    IssueReaction,
    IssueRelation,
    ModuleIssue,
)

JOB, UNDO, CLEAN = "items.import", "items.import_undo", "items.import_clean"
KEPT_FOR = timedelta(hours=24)
BATCH = 200
JOB_SECONDS = 600
# A job that fails this many times in a row ends the import with what it has.
STOP_AFTER = 5
ENTITY_TYPE = "PZ_IMPORT"

# The options that are given for each column.
PER_COLUMN = ("columns", "dates", "values")

State = TaskImport.State
WORKING = (State.QUEUED, State.RUNNING)

audit.register_action("items.imported", "project", keys=("format", "rows"))
audit.register_action("items.import_undone", "project", keys=("undone", "kept"))
ASSIGNED, FINISHED = "import.assigned", "import.finished"
notify.register_kind(ASSIGNED, about_item=False)
notify.register_kind(FINISHED, about_item=False)

log = logging.getLogger("projectzero.imports")


def mine(user, project_id):
    return TaskImport.objects.filter(person=user, project_id=project_id)


@service_accounts.register_owned("templates")
def _own(account_id):
    return TaskImport.objects.filter(person=account_id).exists()


def recent(user, project_id):
    """Those that are being made or can still be taken back, newest first."""
    since = timezone.now() - KEPT_FOR
    rows = mine(user, project_id).filter(Q(state__in=(*WORKING, State.UNDOING)) | Q(finished_at__gt=since))
    return rows.order_by("-created_at")


# The file


def begin(user, project, upload):
    """Keep the file as a draft, with the columns that name a field by themselves."""
    sheet = sheets.read(upload)
    upload.seek(0)
    with transaction.atomic():
        # Without a workspace or a project, so no address of Plane's gives it out.
        file = FileAsset.objects.create(
            asset=ContentFile(upload.read(), name=f"import.{sheet.kind}"),
            size=upload.size,
            entity_type=ENTITY_TYPE,
            is_uploaded=True,
        )
        one = TaskImport.objects.create(project=project, person=user, file=file, file_name=(upload.name or "")[:255])
        jobs.enqueue(CLEAN, {"import": str(one.id)}, run_at=timezone.now() + KEPT_FOR)
    return one


def _read(one, options):
    if one.file is None:
        raise NotFound()
    with one.file.asset.open("rb") as file:
        return sheets.read(file, **{key: options.get(key) for key in ("sheet", "encoding", "separator")})


def plan_of(one, options):
    """What the file becomes with these options."""
    sheet = _read(one, options)
    offer = offers.Offer(one.person, one.project, i18n.locale_of(one.person))
    if options.get("columns") is None:
        options = options | {"columns": plans.automatic(sheet, offer)}
    return plans.Plan(sheet, offer, options)


def _stored(options, names):
    """JSON has no numbers as keys. The names of the columns are for the list of problems."""
    return {
        "names": {str(column): name or get_column_letter(column + 1) for column, name in enumerate(names)},
        **{key: options.get(key) for key in ("sheet", "encoding", "separator")},
        **{key: {str(column): value for column, value in (options.get(key) or {}).items()} for key in PER_COLUMN},
    }


def options_of(one):
    """What `review` was given last."""
    found = one.mapping
    return found | {key: {int(column): value for column, value in found.get(key, {}).items()} for key in PER_COLUMN}


def review(one, given):
    """The plan with these options, which are kept for the list of problems and for the job."""
    if one.state != State.DRAFT:
        raise Conflict("import_started", message_key="imports.import_started")
    plan = plan_of(one, given)
    one.mapping = _stored(plan.options, plan.sheet.names)
    # Reading a large file takes a while, and the import may have been started in another window since.
    drafts = TaskImport.objects.filter(id=one.id, state=State.DRAFT)
    if not drafts.update(mapping=one.mapping, updated_at=timezone.now()):
        raise Conflict("import_started", message_key="imports.import_started")
    return plan


# Making


def start(one, given):
    """Make the statuses, labels and options that are new, then let the job make the work items. Nothing happens unless
    every row can be made, or the person said to leave out the others."""
    with transaction.atomic():
        one = (
            TaskImport.objects.select_for_update(of=("self",))
            .select_related("person", "project", "file")
            .get(id=one.id)
        )
        plan = review(one, given)
        if not plan.has_title:
            raise Invalid("no_title_column", message_key="imports.no_title_column")
        if plan.undecided:
            raise Invalid("dates_undecided", message_key="imports.dates_undecided")
        ready = plan.ready
        if not ready:
            raise Invalid("nothing_to_import", message_key="imports.nothing_to_import")
        if len(ready) < len(plan.rows) and not given["leave_out"]:
            raise Invalid("rows_have_problems", message_key="imports.rows_have_problems")
        if TaskImport.objects.filter(person=one.person, state__in=WORKING).exists():
            raise Conflict("import_in_progress", message_key="imports.import_in_progress")
        needed = _needed(plan, ready)
        if needed:
            offers.make(plan.offer, needed)
        one.state, one.automations = State.QUEUED, given["automations"]
        one.counts = {"total": len(ready), "done": 0, "failed": 0, "left_out": len(plan.rows) - len(ready)}
        one.problems = [as_json(problem) for row in plan.rows if row.is_wrong for problem in row.problems]
        one.save()
        audit.record(
            "items.imported",
            actor=one.person,
            target_id=one.project_id,
            project_id=one.project_id,
            after={"format": plan.sheet.kind, "rows": len(ready)},
        )
        jobs.enqueue(JOB, {"import": str(one.id)}, dedupe_key=f"{JOB}:{one.id}")
    return one


def _needed(plan, ready):
    """`{field key: [names]}` of the new choices that a row which is made uses."""
    used = {
        (key, id)
        for row in ready
        for key, value in row.values.items()
        if key in plan.new
        for id in (value if isinstance(value, list) else [value])
    }
    needed = {
        key: [name for plain, name in called.items() if (key, f"{plans.NEW}:{plain}") in used]
        for key, called in plan.new.items()
    }
    return {key: called for key, called in needed.items() if called}


def as_json(problem):
    return {"row": problem.row, "column": problem.column, "code": problem.code, "value": problem.value[:200]}


def _load(id, *states):
    rows = TaskImport.objects.select_related("person", "project__workspace", "file")
    return rows.filter(id=id, state__in=states).first()


@jobs.handler(JOB)
def _job(payload):
    try:
        ended = execute(payload["import"])
    except Exception:
        job = jobs.current_job()
        if job is None or job.attempts + 1 < STOP_AFTER:
            raise
        one = _load(payload["import"], *WORKING)
        if one:
            _finish(one, stopped=True)
        return
    if not ended:
        jobs.enqueue(JOB, payload, dedupe_key=f"{JOB}:{payload['import']}")


def execute(id, seconds=JOB_SECONDS):
    """Make the rows that are not made yet. Returns False when the time was up before the last one."""
    one = _load(id, *WORKING)
    if one is None:
        return True
    if one.state == State.QUEUED:
        one.state = State.RUNNING
        one.save(update_fields=["state", "updated_at"])
    end = time.monotonic() + seconds
    with crum.impersonate(one.person):
        if not may_import(one.person, one.project):
            _finish(one, stopped=True)
            return True
        options = options_of(one)
        # Read again, because a label or a member may have gone since the person saw the list.
        plan = plan_of(one, options)
        known = {problem["row"] for problem in one.problems}
        lost = [row for row in plan.rows if row.is_wrong and row.number not in known]
        if lost:
            _add(one, failed=len(lost), problems=[problem for row in lost for problem in row.problems])
        made = dict(one.rows.values_list("row", "issue_id"))
        waiting = [row for row in plan.parents_first() if row.number not in made and row.number not in known]
        for rows in batched(waiting, BATCH):
            _batch(one, plan, rows, made)
            if time.monotonic() > end:
                return False
    _finish(one)
    return True


def may_import(person, project):
    here = {PROJECT: project.id}
    return person.is_active and project.archived_at is None and access.can(person.id, PROJECT_ITEMS_WRITE, here)


def _add(one, *, done=0, failed=0, problems=()):
    one.counts |= {"done": one.counts["done"] + done, "failed": one.counts["failed"] + failed}
    one.problems += [as_json(problem) for problem in problems]
    one.save(update_fields=["counts", "problems", "updated_at"])


def _together(one):
    """One transaction. When automations are to keep still, what is written in it carries the name of the import, and so
    does what formulas make of it, see `is_quiet`."""
    return changes.carry_on("" if one.automations else changes.named(one.id))


def _batch(one, plan, rows, made):
    before = dict(one.counts), list(one.problems)
    try:
        with _together(one):
            made |= _write(one, plan, rows, made)
    except OperationalError:
        # The database is not there for a moment: the job tries again.
        raise
    except Exception:
        log.exception("A batch of an import failed")
        one.counts, one.problems = before
        _add(one, failed=len(rows), problems=[plans.Problem(row.number, None, "batch_failed") for row in rows])


def _write(one, plan, rows, made):
    questions, new, refused = plan.offer.questions(), [], []
    here = dict(made)
    for row in rows:
        kind, above = row.parent or (None, None)
        if kind == "row" and above not in here:
            refused.append(plans.Problem(row.number, None, "parent_left_out"))
            continue
        try:
            with transaction.atomic():
                item, written = _item(one, row, here[above] if kind == "row" else above, questions)
        except (plane_create.NotMade, PzError):
            refused.append(plans.Problem(row.number, None, "not_made"))
            continue
        here[row.number] = item.id
        new.append((row, item, written))
    epoch = math.ceil(timezone.now().timestamp())
    seals = plane_create.seals([item.id for _, item, _ in new])
    TaskImportRow.objects.bulk_create(
        TaskImportRow(task_import=one, row=row.number, issue=item, seal=seals[item.id], epoch=epoch)
        for row, item, _ in new
    )
    told = [(item, written) for _, item, written in new]
    plane_create.after_create(told, one.project.workspace.slug, notify=False, epoch=epoch)
    _add(one, done=len(new), failed=len(refused), problems=refused)
    return {row.number: item.id for row, item, _ in new}


def _item(one, row, parent, questions):
    given, project = row.values, one.project
    written = {
        "name": given["title"],
        "description_html": given.get("description") or "<p></p>",
        "priority": given.get("priority") or "none",
        "assignee_ids": given.get("assignee") or [],
        "label_ids": given.get("labels") or [],
    }
    for key, name in (("state", "state_id"), ("start_date", "start_date"), ("due_date", "target_date")):
        if given.get(key):
            written[name] = given[key]
    if given.get("estimate"):
        written["estimate_point"] = given["estimate"]
    if given.get("type"):
        written["type"] = given["type"]
    if parent:
        written["parent_id"] = str(parent)
    item = plane_create.create_item(project, written)
    if given.get("effort"):
        effort.put(one.person, item, given["effort"], history=False)
    custom = {key.removeprefix(offers.CUSTOM): value for key, value in given.items() if key.startswith(offers.CUSTOM)}
    if custom:
        values.set(item.id, custom, [questions[id] for id in custom], check_required=True)
    if given.get("cycle"):
        CycleIssue.objects.create(cycle_id=given["cycle"], issue=item, project=project)
    for id in given.get("modules") or ():
        ModuleIssue.objects.create(module_id=id, issue=item, project=project)
    return item, written


def _finish(one, *, stopped=False):
    now = timezone.now()
    with transaction.atomic():
        if stopped:
            left = one.counts["total"] - one.counts["done"] - one.counts["failed"]
            _add(one, failed=left, problems=[plans.Problem(0, None, "stopped")])
        ended = TaskImport.objects.filter(id=one.id, state__in=WORKING).update(
            state=State.DONE, finished_at=now, updated_at=now
        )
        if not ended:
            return
        jobs.enqueue(CLEAN, {"import": str(one.id)}, run_at=now + KEPT_FOR)
        _tell(one)


def _tell(one):
    """One notice for each person who was given work, not to the one who gave it, and one to that person at the end."""
    given = IssueAssignee.objects.filter(issue__in=one.rows.values("issue")).exclude(assignee=one.person)
    here = {"place": {"project": one.project_id}}
    for person_id, count in given.values_list("assignee").annotate(count=Count("issue")).order_by():
        notify.send(
            ASSIGNED,
            [person_id],
            title_key="imports.notice.assigned_title",
            text_key="imports.notice.assigned_text",
            params={"who": one.person.display_name, "project": one.project.name, "count": count},
            open={"type": "project", "id": str(one.project_id)},
            **here,
        )
    counts = one.counts
    without = counts["failed"] + counts["left_out"]
    notify.send(
        FINISHED,
        [one.person_id],
        title_key="imports.notice.finished_title",
        text_key="imports.notice.finished_text_some" if without else "imports.notice.finished_text",
        params={"project": one.project.name, "done": counts["done"], "without": without},
        open={"type": "import", "id": str(one.id), "project": str(one.project_id)},
        **here,
    )


def is_quiet(change):
    """Whether an import that keeps automations still made this change, or its undo. What people and rules do with the
    work items later does not carry its name."""
    if change.by_person or change.rule_id:
        return False
    return TaskImport.objects.filter(id=change.chain_id, automations=False).exists()


# Taking it back


def undo_until(one):
    """Until when it can be taken back, or None."""
    if one.state != State.DONE or not one.counts.get("done") or one.finished_at + KEPT_FOR <= timezone.now():
        return None
    return one.finished_at + KEPT_FOR


def undo(one):
    with transaction.atomic():
        one = TaskImport.objects.select_for_update().get(id=one.id)
        if undo_until(one) is None:
            raise Conflict("undo_closed", message_key="imports.undo_closed")
        one.state = State.UNDOING
        one.save(update_fields=["state", "updated_at"])
        jobs.enqueue(UNDO, {"import": str(one.id)}, dedupe_key=f"{UNDO}:{one.id}")
    return one


@jobs.handler(UNDO)
@transaction.atomic
def _undo(payload):
    one = _load(payload["import"], State.UNDOING)
    if one is None:
        return
    rows = {row.issue_id: row for row in one.rows.all()}
    items = dict(Issue.objects.select_for_update(of=("self",)).filter(id__in=rows).values_list("id", "parent_id"))
    kept = _kept(rows, items)
    gone = [id for id in items if id not in kept]
    now = timezone.now()
    with crum.impersonate(one.person), _together(one):
        Issue.objects.filter(id__in=gone).update(deleted_at=now)
        for id in gone:
            transaction.on_commit(partial(soft_delete_related_objects.delay, "db", "issue", str(id)), robust=True)
        plane_create.after_delete(gone, one.person_id, one.project_id)
        one.rows.filter(issue__in=kept).update(kept=True)
        one.state, one.undone_at = State.UNDONE, now
        one.counts |= {"undone": len(gone), "kept": len(kept)}
        one.save()
        audit.record(
            "items.import_undone",
            actor=one.person,
            target_id=one.project_id,
            project_id=one.project_id,
            after={"undone": len(gone), "kept": len(kept)},
        )


def _changed(rows, items):
    """Those of `items` that somebody changed or added something to since they were made."""
    ids = list(items)
    found = {id for id, seal in plane_create.seals(ids).items() if seal != rows[id].seal}
    history = IssueActivity.objects.filter(issue__in=ids).values_list("issue").annotate(last=Max("epoch")).order_by()
    found |= {id for id, last in history if last and last > rows[id].epoch}
    found |= {id for id, last in values.last_written(ids).items() if last > rows[id].created_at}
    for model, column in (
        *((model, "issue") for model in (IssueComment, IssueLink, IssueReaction, IssueRelation, FileAsset, TimeEntry)),
        (IssueRelation, "related_issue"),
    ):
        found |= set(model.objects.filter(**{f"{column}__in": ids}).values_list(column, flat=True))
    # Somebody hung their own work below it.
    others = Issue.objects.filter(parent__in=ids).exclude(id__in=ids)
    return found | set(others.values_list("parent", flat=True))


def _kept(rows, items):
    """What changed, and what other work that stays needs: a work item takes the ones below it along when it is deleted,
    and a relation field that names it would be empty."""
    needs = defaultdict(set)
    for id, parent in items.items():
        needs[id].add(parent)
    for id, named in values.pointing_at(list(items)):
        needs[id].add(named)
    kept, waiting = set(), [*_changed(rows, items), *(id for id in needs if id not in items)]
    while waiting:
        id = waiting.pop()
        if id not in kept:
            kept.add(id)
            waiting += needs[id] & items.keys()
    return kept & items.keys()


# What goes after a day


@jobs.handler(CLEAN)
def _clean(payload):
    with transaction.atomic():
        one = TaskImport.objects.select_for_update(of=("self",)).select_related("file")
        one = one.filter(id=payload["import"]).first()
        if one is None:
            return
        file = one.file
        if one.state == State.DRAFT:
            one.delete()
        elif one.state == State.UNDOING:
            # The trace of the rows says what may go.
            jobs.enqueue(CLEAN, payload, run_at=timezone.now() + KEPT_FOR)
            return
        elif one.finished_at and one.finished_at + KEPT_FOR <= timezone.now():
            one.file, one.problems, one.mapping = None, [], {}
            one.save(update_fields=["file", "problems", "mapping", "updated_at"])
            one.rows.all().delete()
        else:
            # Still at work, or ended a moment ago. The end queued this again.
            return
        if file:
            file.delete(soft=False)
            transaction.on_commit(partial(file.asset.storage.delete, file.asset.name), robust=True)
