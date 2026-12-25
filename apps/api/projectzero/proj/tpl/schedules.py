# SPDX-License-Identifier: AGPL-3.0-only

"""Recurring work: a template made again and again in one project ("Recurring work").

A schedule is a template, a project and the rule of `items/repeat.py`, or a set number of days after the top work item
of the last one reached a state of the group completed or cancelled. The job `templates.schedules`, which beat queues
every 15 minutes, starts a run as the owner for each schedule that is on and due, with the key
`schedule:<id>:<start day>`, so one occurrence is made at most once. A server that was down makes the latest missed
occurrence and no older ones. The owner's rights are those of the moment: an owner who left or may no longer create
there, or a template that is gone, pauses the schedule, and the owner and the project's managers are told. Three failed
occurrences in a row pause it too, and the owner is told.

A schedule is served to its owner and to the holders of `project.manage` in its project. Only the owner changes what it
makes. A manager may pause, end or delete it, or explicitly resume it under their own account.
"""

import logging
import uuid
from collections import defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import crum
from django.db import transaction
from django.db.models import Case, F, Q, Value, When
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import audit, i18n, jobs, notify
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE, PROJECT_READ
from projectzero.core.views import PzAPIView, page_size
from projectzero.items import formulas, repeat, status_sets
from projectzero.items.formula import Env, check, evaluate
from projectzero.items.formula.check import TemplateNames
from projectzero.items.formula.problems import TEMPLATE
from projectzero.org import access, service_accounts
from projectzero.org.tokens.service import register_lasting
from projectzero.proj.template_models import Schedule, Template, TemplateInstance, TemplateRun
from projectzero.proj.tpl import answers, runs, sharing, use
from plane.db.models import Issue
from plane.db.models.user import User

log = logging.getLogger(__name__)

JOB = "templates.schedules"
FAILURES_TO_PAUSE = 3
MOST_DAYS = 365
MOST_PER_OWNER = 100
PAGE = 50
# A server that was down for years would otherwise count every day it missed.
MOST_STEPS = 5000

ON, PAUSED, ENDED = Schedule.State.ON, Schedule.State.PAUSED, Schedule.State.ENDED
OWNER_LEFT, CANNOT_CREATE, TEMPLATE_GONE, FAILED = "owner_left", "cannot_create", "template_gone", "failed_three_times"

PAUSED_KIND, FAILED_KIND = "template.schedule_paused", "template.schedule_failed"
# For their information, so each can be switched off.
notify.register_kind(PAUSED_KIND, about_item=False)
notify.register_kind(FAILED_KIND, about_item=False)
SET, TARGET = "template.schedule_set", "template_schedule"
audit.register_action(SET, TARGET)


class Repeat(serializers.Serializer):
    unit = serializers.ChoiceField(repeat.UNITS)
    every = serializers.IntegerField(min_value=1, max_value=99, default=1)
    days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6), required=False, min_length=1, max_length=7
    )


class ScheduleBody(serializers.Serializer):
    # Or `work_item`, for "Repeat" on a work item: its template is made with the schedule.
    template = serializers.UUIDField(required=False)
    work_item = serializers.UUIDField(required=False, allow_null=True)
    project = serializers.UUIDField()
    repeat = Repeat(required=False, allow_null=True)
    after_done_days = serializers.IntegerField(min_value=0, max_value=MOST_DAYS, required=False, allow_null=True)
    ahead_days = serializers.IntegerField(min_value=0, max_value=MOST_DAYS, required=False, default=0)
    values = serializers.DictField(child=serializers.DictField(), required=False, default=dict)
    # The start day of the first occurrence, or of the next one when the schedule is changed.
    start_on = serializers.DateField(required=False, allow_null=True)
    ends_on = serializers.DateField(required=False, allow_null=True)
    state = serializers.ChoiceField((ON, PAUSED), required=False, default=ON)
    resume_as_me = serializers.BooleanField(required=False)


def _invalid(fields):
    return Invalid("invalid_schedule", {"fields": fields}, message_key="templates.invalid_schedule")


def _valid(data, *, partial=False):
    body = ScheduleBody(data=data, partial=partial)
    if body.is_valid():
        return body.validated_data
    codes = serializers.ValidationError(body.errors).get_codes()
    raise _invalid({key: _first(inner) for key, inner in codes.items()})


def _first(codes):
    if isinstance(codes, dict):
        return _first(next(inner for inner in codes.values() if inner))
    if isinstance(codes, list):
        return _first(next(inner for inner in codes if inner))
    return codes


# What a schedule asks for


def _settle(owner, asked, today):
    """The template the owner may use, the project where they may add work items, and the rule, checked as the owner.
    Returns the template and the project."""
    if asked.get("template") is None:
        raise _invalid({"template": "required"})
    template = sharing.get_for(owner.id, asked["template"])
    if template.kind == Template.Kind.PROJECT:
        # A schedule makes work in a project it names; a Project template makes a new project each time.
        raise _invalid({"template": "not_for_projects"})
    if template.current_version is None or template.hidden_at is not None:
        raise _invalid({"template": "not_published"})
    project = use.target_of(owner, template, {"project": asked["project"]}, create_labels=False).project
    rule, after = asked.get("repeat"), asked.get("after_done_days")
    if rule is None and after is None:
        raise _invalid({"repeat": "required"})
    if rule is not None and after is not None:
        raise _invalid({"after_done_days": "not_with_repeat"})
    if after is not None and template.kind != Template.Kind.WORK_ITEM:
        raise _invalid({"after_done_days": "work_items_only"})
    start, ends = asked.get("start_on"), asked.get("ends_on")
    if start is not None and ends is not None and ends < start:
        raise _invalid({"ends_on": "before_start"})
    return template, project


def _repeating(owner, asked):
    """For "Repeat" on a work item: a template of it, made for this schedule alone in the same transaction.
    The work item must be in the schedule's project."""
    # `capture` reaches this module through `views`.
    from projectzero.proj.tpl import capture

    if asked.get("template") is not None:
        raise _invalid({"template": "not_with_work_item"})
    # A loan of one item for emergency access does not open its project for scheduling.
    if not Issue.issue_objects.filter(id=asked["work_item"], project__in=access.readable(owner.id)[0]).exists():
        raise NotFound()
    template, project = capture.for_schedule(owner, asked["work_item"], i18n.current_locale())
    if project.id != asked["project"]:
        raise _invalid({"work_item": "not_in_project"})
    return {"template": template.id}


def _values(content, given):
    """For each variable a fixed value, cleaned as a run cleans it, or a rule that gives a date from START. A required
    variable without a default needs one of them."""
    variables = {one["key"]: one for one in content.get("variables", [])}
    kept, wrong = {}, {}
    for key, entry in given.items():
        variable = variables.get(key)
        if variable is None:
            wrong[key] = "unknown_variable"
        elif set(entry) == {"value"}:
            try:
                value = answers.clean(variable, entry["value"])
            except answers.Wrong:
                wrong[key] = "invalid"
                continue
            if value is not None:
                kept[key] = {"value": answers.as_json(value)}
        elif set(entry) == {"rule"} and isinstance(entry["rule"], str):
            if variable.get("type") != "date":
                wrong[key] = "rule_for_dates_only"
            elif not _rule(entry["rule"]).ok:
                wrong[key] = "invalid_rule"
            else:
                kept[key] = {"rule": entry["rule"]}
        else:
            wrong[key] = "invalid"
    for key, variable in variables.items():
        if variable.get("required") and key not in kept and key not in wrong and variable.get("default") is None:
            wrong[key] = "required"
    if wrong:
        raise _invalid({"values": wrong})
    return kept


def _rule(source):
    """A rule of a schedule reads TODAY and START and nothing of the template."""
    return check(source, dialect=TEMPLATE, names=TemplateNames())


def _answers(values, env):
    """The answers of one occurrence: the fixed values, and each rule worked out with START as its day."""
    found = {}
    for key, entry in values.items():
        if "value" in entry:
            found[key] = entry["value"]
            continue
        checked = _rule(entry["rule"])
        if checked.ok:
            result = evaluate(checked.tree, checked.type, env)
            if result.value is not None:
                found[key] = answers.as_json(result.value)
    return found


def _given(schedule, start, today, calendar):
    """The body of the run of one occurrence."""
    env = Env(today=today, dialect=TEMPLATE, start=start, calendar=calendar)
    row = {"start": start, "values": _answers(schedule.values, env), "project": {}}
    return {"target": {"project": schedule.project_id}, "rows": [row], "cells": "values", "create_labels": False}


def _plan_first(owner, schedule, today, *, preview=False):
    """The first occurrence planned as a run would plan it, so that a schedule that could never make anything is not
    saved."""
    start = schedule.next_start_on or today
    calendar = formulas.working_calendar()
    with crum.impersonate(owner):
        given = _given(schedule, start, today, calendar)
        found = use.planned(owner, schedule.template_id, given, calendar=calendar)
    if preview:
        plan = found.plans[0].as_json()
        return {"rows": [{key: plan[key] for key in ("ok", "problems", "left_out", "top", "counts")}], "plan": plan}
    problems = found.plans[0].problems
    if problems:
        raise Invalid("schedule_has_problems", {"problems": problems}, message_key="templates.schedule_has_problems")


# When


def _zone():
    return ZoneInfo(OrgSettings.get().timezone or "UTC")


def _run_at(start, ahead):
    """The beginning of the day the occurrence is made, in the organization's time zone."""
    return datetime.combine(start - timedelta(days=ahead), time.min, tzinfo=_zone())


def _following(rule, day):
    return repeat.next_date(rule, day, day, OrgSettings.get().week_starts)


def _on_or_after(rule, start, day):
    """The first start day of the rule that is not before `day`."""
    if start >= day:
        return start
    return repeat.next_date(rule, start, day - timedelta(days=1), OrgSettings.get().week_starts)


def _latest_due(schedule, today):
    """The latest occurrence that is due by now: one whose day of making has come. Older ones that were missed are not
    made. None when it would start after the schedule's end."""
    start = schedule.next_start_on
    if schedule.repeat is not None:
        horizon = today + timedelta(days=schedule.ahead_days)
        for _ in range(MOST_STEPS):
            following = _following(schedule.repeat, start)
            if following > horizon or (schedule.ends_on and following > schedule.ends_on):
                break
            start = following
    if schedule.ends_on and start > schedule.ends_on:
        return None
    return start


def _timed(schedule):
    """`next_run_at` as `next_start_on` and the state say, and the end when the next start is past `ends_on`."""
    start, ends = schedule.next_start_on, schedule.ends_on
    if schedule.state == ON and start and ends and start > ends:
        schedule.state, schedule.next_start_on = ENDED, None
    on = schedule.state == ON and schedule.next_start_on is not None
    schedule.next_run_at = _run_at(schedule.next_start_on, schedule.ahead_days) if on else None


# The job


def queue(*, dispatch=True):
    """Queue the job unless one already waits."""
    return jobs.enqueue(JOB, {}, dedupe_key=JOB, dispatch=dispatch)


@jobs.handler(JOB)
def _job(payload):
    tick()


def tick(now=None):
    """Set the next start of the schedules whose last one was finished, then make what is due. Returns how many
    schedules were due."""
    now = now or timezone.now()
    today = timezone.localdate(now, timezone=_zone())
    _watch_finished(today)
    due = Schedule.objects.filter(state=ON, next_run_at__lte=now).order_by("next_run_at", "id")
    ids = list(due.values_list("id", flat=True)[:500])
    for schedule_id in ids:
        try:
            _due(schedule_id, today, now)
        except Exception:
            # One schedule must not stop the others. It is due again at the next tick.
            log.exception("The schedule %s could not make its occurrence", schedule_id)
    return len(ids)


def _watch_finished(today):
    """The next start of a schedule that counts days after the last one: once its top work item is in a state of the
    group completed or cancelled, or deleted, the next one starts that many days later."""
    waiting = Schedule.objects.filter(state=ON, after_done_days__isnull=False, next_start_on=None)
    rows = list(waiting.exclude(last_root_id=None).values_list("id", "last_root_id", "after_done_days", "ahead_days"))
    if not rows:
        return
    roots = Issue.all_objects.filter(id__in=[row[1] for row in rows]).select_related("state")
    found = {issue.id: issue for issue in roots}
    zone = _zone()
    for schedule_id, root_id, days, ahead in rows:
        issue = found.get(root_id)
        if issue is None or issue.deleted_at is not None:
            finished = today
        elif status_sets.is_finished(issue.state):
            finished = timezone.localdate(issue.completed_at or issue.updated_at, timezone=zone)
        else:
            continue
        start = max(finished + timedelta(days=days), today)
        Schedule.objects.filter(id=schedule_id, state=ON, next_start_on=None, last_root_id=root_id).update(
            next_start_on=start, next_run_at=_run_at(start, ahead), updated_at=timezone.now()
        )


@transaction.atomic
def _due(schedule_id, today, now):
    # A second scheduler must neither repeat notifications nor count one failed
    # occurrence twice. Recheck eligibility under the same lock as the advance.
    schedule = (
        Schedule.objects.select_for_update(of=("self",), skip_locked=True)
        .select_related("owner", "template", "project")
        .filter(id=schedule_id, state=ON, next_run_at__lte=now)
        .first()
    )
    if schedule is None:
        return
    if reason := why_not(schedule):
        pause(schedule, reason)
        return
    start = _latest_due(schedule, today)
    if start is None:
        Schedule.objects.filter(id=schedule.id, state=ON).update(
            state=ENDED, next_start_on=None, next_run_at=None, updated_at=timezone.now()
        )
        return
    try:
        _start(schedule, start, today)
    except NotFound:
        pause(schedule, TEMPLATE_GONE)
        return
    except Refused:
        pause(schedule, CANNOT_CREATE)
        return
    except Conflict as refused:
        if refused.code == "run_in_progress":
            # Two of the owner's own runs are being made: the next tick tries again.
            return
        _failed(schedule, start, _message(refused, schedule.owner))
    except Invalid as refused:
        _failed(schedule, start, _message(refused, schedule.owner))
    _advance(schedule, start)


def _message(refused, owner):
    """Why the occurrence was not made, in the owner's language: the first problem of its row, or the error."""
    for row in refused.details.get("rows", []):
        for problem in row.get("problems", []):
            return problem["message"]
    return i18n.t(refused.message_key, i18n.locale_of(owner), **refused.details)


def _start(schedule, start, today):
    """The run of one occurrence, as the owner and with their rights now. The key makes it once."""
    owner = schedule.owner
    key = f"schedule:{schedule.id}:{start.isoformat()}"
    calendar = formulas.working_calendar()
    with crum.impersonate(owner):
        given = _given(schedule, start, today, calendar)
        run, _ = runs.start(owner, schedule.template_id, given, key, schedule_id=schedule.id, calendar=calendar)
    return run


def _advance(schedule, start):
    """Move to the occurrence after `start`; one that counts days after the last one waits for it to be finished. Only
    if nothing else moved it meanwhile."""
    following = _following(schedule.repeat, start) if schedule.repeat is not None else None
    changes = {"next_start_on": following, "last_start_on": start, "updated_at": timezone.now()}
    if following is not None and schedule.ends_on and following > schedule.ends_on:
        changes |= {"state": ENDED, "next_start_on": None}
    on = changes.get("state", ON) == ON and changes["next_start_on"] is not None
    changes["next_run_at"] = _run_at(changes["next_start_on"], schedule.ahead_days) if on else None
    Schedule.objects.filter(id=schedule.id, state=ON, next_start_on=schedule.next_start_on).update(**changes)


def why_not(schedule):
    """Why the schedule cannot make anything now, or "": its owner left, the template is gone or out of their reach,
    or they may no longer add work items to the project."""
    owner, template = schedule.owner, schedule.template
    if not owner.is_active:
        return service_accounts.PAUSED if service_accounts.is_paused(owner.id) else OWNER_LEFT
    if template is None or template.current_version_id is None or template.hidden_at is not None:
        return TEMPLATE_GONE
    if not sharing.visible_to(owner.id).filter(id=template.id).exists():
        return TEMPLATE_GONE
    here = {PROJECT: schedule.project_id}
    readable = access.readable(owner.id)[0].filter(id=schedule.project_id).exists()
    if not readable or not access.can(owner.id, PROJECT_ITEMS_WRITE, here):
        return CANNOT_CREATE
    return ""


def _managers(schedule):
    return set(access.holders(PROJECT_MANAGE, {PROJECT: schedule.project_id}))


def _owners(schedule):
    """The owner. A service account reads no notices, so whoever looks after it hears of its schedules, or the managers
    of the project when none of them may open it."""
    if not schedule.owner.is_bot:
        return {schedule.owner_id}
    here, keepers = {PROJECT: schedule.project_id}, service_accounts.keepers(schedule.owner_id)
    return {id for id in keepers if access.can(id, PROJECT_READ, here)} or _managers(schedule)


def pause(schedule, reason, *, managers=True):
    """Pause with a reason, and tell the owner and, unless the schedule only failed, the project's managers."""
    paused = Schedule.objects.filter(id=schedule.id, state=ON).update(
        state=PAUSED, pause_reason=reason, next_run_at=None, updated_at=timezone.now()
    )
    if paused:
        _tell_of_pause(schedule, reason, managers)


def _tell_of_pause(schedule, reason, managers=True):
    told = _owners(schedule) | (_managers(schedule) if managers else set())
    why = f"templates.schedule.pause.{reason}"
    _tell(PAUSED_KIND, told, schedule, "paused", reason=lambda locale: i18n.t(why, locale))


def _failed(schedule, start, message):
    """One failure more, told to the owner; the third in a row pauses the schedule."""
    Schedule.objects.filter(id=schedule.id).update(failures=F("failures") + 1, updated_at=timezone.now())
    schedule.failures = Schedule.objects.values_list("failures", flat=True).get(id=schedule.id)
    if schedule.failures >= FAILURES_TO_PAUSE:
        pause(schedule, FAILED, managers=False)
        return
    _tell(
        FAILED_KIND,
        _owners(schedule),
        schedule,
        "failed",
        day=lambda locale: answers.day(start, locale),
        reason=lambda locale: message,
    )


def ran(run, state):
    """After a run of a schedule ended: what it made, or one failure more. One that counts days after the last one and
    failed tries again the next day, because no work item will be finished to count from."""
    schedule = Schedule.objects.select_related("owner", "template", "project").filter(id=run.schedule_id).first()
    if schedule is None:
        return
    instance = run.instances.order_by("position").first()
    if instance is None:
        return
    if state == TemplateRun.State.DONE:
        Schedule.objects.filter(id=schedule.id).update(
            failures=0, last_root_id=instance.root_id, last_start_on=instance.start_on, updated_at=timezone.now()
        )
        return
    _failed(schedule, instance.start_on, (instance.error or {}).get("message", ""))
    if schedule.after_done_days is not None:
        retry = max(instance.start_on, use.org_today()) + timedelta(days=1)
        waiting = Q(next_start_on=None) | Q(next_start_on=instance.start_on)
        Schedule.objects.filter(waiting, id=schedule.id, state=ON).update(
            next_start_on=retry, next_run_at=_run_at(retry, schedule.ahead_days), updated_at=timezone.now()
        )


def _tell(kind, recipients, schedule, what, **texts):
    """One notice to each person in their language. The template is named to those who may see it."""
    people = User.objects.filter(id__in=list(recipients), is_active=True).select_related("profile")
    seeing = set()
    if schedule.template_id:
        for person in people:
            if sharing.visible_to(person.id).filter(id=schedule.template_id).exists():
                seeing.add(person.id)
    groups = defaultdict(list)
    for person in people:
        groups[(i18n.locale_of(person), person.id in seeing)].append(person.id)
    for (locale, sees), ids in groups.items():
        template = _label(schedule, locale) if sees else i18n.t("templates.schedule.some_template", locale)
        params = {"template": template, "project": schedule.project.name}
        params |= {name: text(locale) for name, text in texts.items()}
        notify.send(
            kind,
            ids,
            place={"project": schedule.project_id},
            title_key=f"templates.schedule.{what}_title",
            text_key=f"templates.schedule.{what}_text",
            params=params,
        )


def _label(schedule, locale):
    template = schedule.template
    if template is not None:
        return i18n.label(template.name_en, template.name_ar, locale)
    return i18n.label(schedule.template_name_en, schedule.template_name_ar, locale)


def template_deleted(template):
    """The schedules of a template that is being deleted pause, and their owners and managers are told."""
    for schedule in Schedule.objects.select_related("owner", "template", "project").filter(template=template, state=ON):
        pause(schedule, TEMPLATE_GONE)


def in_use(template_id):
    """How many schedules make work from the template and have not ended."""
    return Schedule.objects.filter(template_id=template_id).exclude(state=ENDED).count()


# The answer


def _shape(schedule, user_id, locale, *, sees_template, last_run, acts=True):
    """`acts`: the caller is its owner or manages its project. Anyone else, who sees it on a work item, learns when it
    makes what, and not the values it fills in."""
    template, mine = schedule.template, schedule.owner_id == user_id
    label = _label(schedule, locale) if sees_template else None
    reason = schedule.pause_reason
    return {
        "id": schedule.id,
        "created_at": schedule.created_at,
        "template": {"id": schedule.template_id, "label": label, "kind": template.kind if template else None},
        "project": {"id": schedule.project_id, "name": schedule.project.name},
        "owner": {"id": schedule.owner_id, "display_name": schedule.owner.display_name},
        "mine": mine,
        "repeat": schedule.repeat,
        "after_done_days": schedule.after_done_days,
        "ahead_days": schedule.ahead_days,
        "values": schedule.values if mine else {},
        "work_item": schedule.work_item_id,
        "next_start_on": schedule.next_start_on,
        "next_run_at": schedule.next_run_at,
        "last_start_on": schedule.last_start_on,
        "last_root_id": schedule.last_root_id,
        "last_run": last_run
        and {
            "id": last_run["id"] if last_run["created_by_id"] == user_id else None,
            "state": last_run["state"],
            "at": last_run["created_at"],
        },
        "state": schedule.state,
        "pause_reason": reason or None,
        "pause_message": i18n.t(f"templates.schedule.pause.{reason}", locale) if reason else None,
        "ends_on": schedule.ends_on,
        "failures": schedule.failures,
        "can": {
            "change": mine,
            "pause": acts and schedule.state == ON,
            "resume": mine and schedule.state != ON,
            "resume_as_me": bool(
                acts
                and not mine
                and schedule.state == PAUSED
                and sees_template
                and template
                and not template.for_schedule
                and template.current_version_id
                and not template.hidden_at
                and access.can(user_id, PROJECT_ITEMS_WRITE, {PROJECT: schedule.project_id})
            ),
            "delete": acts,
            "run_now": mine and schedule.state == ON and schedule.next_start_on is not None,
        },
    }


def _shapes(schedules, user_id, locale, acting=None):
    ids = [schedule.id for schedule in schedules]
    template_ids = {schedule.template_id for schedule in schedules if schedule.template_id}
    seen = set(sharing.visible_to(user_id).filter(id__in=template_ids).values_list("id", flat=True))
    latest = (
        TemplateRun.objects.filter(schedule_id__in=ids)
        .order_by("schedule_id", "-created_at")
        .distinct("schedule_id")
        .values("id", "created_by_id", "schedule_id", "state", "created_at")
    )
    last_runs = {row["schedule_id"]: row for row in latest} if ids else {}
    return [
        _shape(
            schedule,
            user_id,
            locale,
            # The owner saw the template that was deleted; nobody else learns its name.
            sees_template=schedule.template_id in seen if schedule.template_id else schedule.owner_id == user_id,
            last_run=last_runs.get(schedule.id),
            acts=acting is None or schedule.id in acting,
        )
        for schedule in schedules
    ]


def _readable_project(user_id, value):
    """The project of `?project=` if the person can read it; None for anything else, so that the answer tells nothing
    about a project they cannot read."""
    try:
        project_id = uuid.UUID(str(value))
    except ValueError:
        return None
    return access.readable(user_id)[0].filter(id=project_id).values_list("id", flat=True).first()


def _of_work_item(user_id, value):
    """The schedules that repeat a work item: the one "Repeat" was chosen on, and the one that made it. Whoever can open
    the work item sees them, so that its panel says that it repeats."""
    try:
        item = uuid.UUID(str(value))
    except ValueError:
        return []
    if not access.visible_issue_ids(user_id, [item]):
        return []
    made_it = TemplateInstance.objects.filter(root_id=item, run__schedule_id__isnull=False).values("run__schedule_id")
    rows = (
        Schedule.objects.select_related("owner", "template", "project")
        .filter(Q(work_item_id=item) | Q(id__in=made_it))
        .annotate(order=Case(When(state=ON, then=Value(0)), When(state=PAUSED, then=Value(1)), default=Value(2)))
        .order_by("order", "-created_at")
    )
    found = list(rows[:PAGE])
    acting = {one.id for one in found if one.owner_id == user_id or _manages(user_id, one.project_id)}
    return _shapes(found, user_id, i18n.current_locale(), acting)


def _manages(user_id, project_id):
    return access.can(user_id, PROJECT_MANAGE, {PROJECT: project_id})


def _reachable(user_id, schedule_id, *, lock=False):
    """The schedule, for its owner and the project's managers. Anyone else is told it does not exist."""
    rows = Schedule.objects.select_related("owner", "template", "project")
    if lock:
        rows = rows.select_for_update(of=("self",))
    schedule = rows.filter(id=schedule_id).first()
    if schedule is None or not (schedule.owner_id == user_id or _manages(user_id, schedule.project_id)):
        raise NotFound()
    return schedule


def _answer(schedule, request, status=200):
    schedule = Schedule.objects.select_related("owner", "template", "project").get(id=schedule.id)
    [found] = _shapes([schedule], request.user.id, i18n.current_locale())
    return Response(found, status=status)


class SchedulesView(PzAPIView):
    """`GET`, `POST template-schedules/`: the caller's schedules, or with `?project=` those of one project: all of them
    for its managers, their own for anyone else."""

    access_rule = "signed_in"

    def get(self, request):
        user_id, query = request.user.id, request.query_params
        if query.get("work_item"):
            return Response({"results": _of_work_item(user_id, query["work_item"]), "next_cursor": None})
        rows = Schedule.objects.select_related("owner", "template", "project")
        if query.get("project"):
            project_id = _readable_project(user_id, query["project"])
            if project_id is None:
                return Response({"results": [], "next_cursor": None})
            rows = rows.filter(project_id=project_id)
            if not _manages(user_id, project_id):
                rows = rows.filter(owner=user_id)
        else:
            rows = rows.filter(owner=user_id)
        order = Case(When(state=ON, then=Value(0)), When(state=PAUSED, then=Value(1)), default=Value(2))
        rows = rows.annotate(order=order).order_by("order", F("next_start_on").asc(nulls_last=True), "created_at", "id")
        try:
            first = max(int(query.get("cursor") or 0), 0)
        except ValueError:
            first = 0
        size = page_size(request, PAGE)
        page = list(rows[first : first + size + 1])
        return Response(
            {
                "results": _shapes(page[:size], user_id, i18n.current_locale()),
                "next_cursor": str(first + size) if len(page) > size else None,
            }
        )

    def post(self, request):
        return _prepare(request, preview=False)


class SchedulePreviewView(PzAPIView):
    """Preview the first occurrence, rolling back any private work-item capture."""

    access_rule = "signed_in"

    def post(self, request):
        return _prepare(request, preview=True)


def _prepare(request, *, preview):
    asked, owner = _valid(request.data), request.user
    if "resume_as_me" in asked:
        raise _invalid({"resume_as_me": "not_on_create"})
    if not preview and Schedule.objects.filter(owner=owner).exclude(state=ENDED).count() >= MOST_PER_OWNER:
        raise Conflict("too_many_schedules", {"most": MOST_PER_OWNER}, message_key="templates.schedule.too_many")
    today = use.org_today()
    start = asked.get("start_on") or today
    if start < today:
        raise _invalid({"start_on": "in_the_past"})
    with transaction.atomic():
        if asked.get("work_item") is not None:
            asked |= _repeating(owner, asked)
        template, project = _settle(owner, asked, today)
        schedule = _new(owner, asked, template, project, start)
        if schedule.work_item_id and schedule.after_done_days is not None and not asked.get("start_on"):
            # The work item it was chosen on is the last one: the next one waits until it is finished.
            schedule.next_start_on, schedule.last_root_id = None, schedule.work_item_id
        if preview:
            answer = _plan_first(owner, schedule, today, preview=True)
            transaction.set_rollback(True)
            return Response(answer)
        _plan_first(owner, schedule, today)
        _timed(schedule)
        schedule.save()
        _log(schedule, owner)
    return _answer(schedule, request, status=201)


def _log(schedule, user):
    audit.record(SET, actor=user, target_id=schedule.id, project_id=schedule.project_id, private=True)


def _going_on(user_id, entries):
    ids = {entry.target_id for entry in entries}
    rows = Schedule.objects.select_related("template").filter(id__in=ids, state=ON)
    return [(schedule.id, _label(schedule, i18n.current_locale())) for schedule in rows]


register_lasting(TARGET, _going_on)


def _new(owner, asked, template, project, start):
    return Schedule(
        template=template,
        template_name_en=template.name_en,
        template_name_ar=template.name_ar,
        owner=owner,
        project=project,
        repeat=repeat.starting(asked["repeat"], start) if asked.get("repeat") else None,
        after_done_days=asked.get("after_done_days"),
        ahead_days=asked["ahead_days"],
        values=_values(template.current_version.payload, asked["values"]),
        next_start_on=start,
        state=asked["state"],
        ends_on=asked.get("ends_on"),
        work_item_id=asked.get("work_item"),
    )


class ScheduleView(PzAPIView):
    """`GET`, `PATCH`, `DELETE template-schedules/{id}/`."""

    access_rule = "signed_in"

    def get(self, request, schedule_id):
        return _answer(_reachable(request.user.id, schedule_id), request)

    def patch(self, request, schedule_id):
        asked, user = _valid(request.data, partial=True), request.user
        with transaction.atomic():
            schedule = _reachable(user.id, schedule_id, lock=True)
            mine = schedule.owner_id == user.id
            if "work_item" in asked:
                # What a schedule repeats is chosen once.
                raise _invalid({"work_item": "cannot_change"})
            if asked.pop("resume_as_me", False):
                if (
                    mine
                    or schedule.state != PAUSED
                    or asked.get("state") != ON
                    or set(asked) - {"state", "values"}
                    or not schedule.template_id
                    or schedule.template.for_schedule
                    or not sharing.visible_to(user.id).filter(id=schedule.template_id).exists()
                ):
                    raise Refused("cannot_change_schedule", message_key="templates.schedule.cannot_change")
                if Schedule.objects.filter(owner=user).exclude(state=ENDED).count() >= MOST_PER_OWNER:
                    raise Conflict(
                        "too_many_schedules", {"most": MOST_PER_OWNER}, message_key="templates.schedule.too_many"
                    )
                schedule.owner = user
                # Validate a fresh set of answers with the new owner's permissions.
                asked.setdefault("values", {})
                mine = True
            if not mine and asked.get("state") == ON:
                raise Refused("cannot_change_schedule", message_key="templates.schedule.cannot_change")
            shaping = set(asked) - {"state", "ends_on"}
            if shaping and not mine:
                raise Refused("cannot_change_schedule", message_key="templates.schedule.cannot_change")
            today = use.org_today()
            if shaping:
                _reshape(schedule, asked, today)
            if "ends_on" in asked:
                schedule.ends_on = asked["ends_on"]
            if "state" in asked and asked["state"] != schedule.state:
                if asked["state"] == PAUSED:
                    schedule.state, schedule.pause_reason = PAUSED, ""
                else:
                    _resume(schedule, today)
            # An end before the next start ends the schedule.
            _timed(schedule)
            schedule.save()
            _log(schedule, user)
        return _answer(schedule, request)

    def delete(self, request, schedule_id):
        with transaction.atomic():
            schedule = _reachable(request.user.id, schedule_id, lock=True)
            template_id = schedule.template_id
            schedule.delete()
            # A template made for this schedule alone goes with its last schedule.
            if template_id and not Schedule.objects.filter(template_id=template_id).exists():
                Template.objects.filter(id=template_id, for_schedule=True).delete()
        return Response(status=204)


def _reshape(schedule, asked, today):
    """What the owner changed in what the schedule makes, checked again as at the start."""
    rule = asked["repeat"] if "repeat" in asked else _plain(schedule.repeat)
    after = asked["after_done_days"] if "after_done_days" in asked else schedule.after_done_days
    if asked.get("repeat") is not None and "after_done_days" not in asked:
        after = None
    if asked.get("after_done_days") is not None and "repeat" not in asked:
        rule = None
    merged = {
        "template": asked.get("template", schedule.template_id),
        "project": asked.get("project", schedule.project_id),
        "repeat": rule,
        "after_done_days": after,
        "start_on": asked.get("start_on"),
        "ends_on": asked.get("ends_on", schedule.ends_on),
    }
    template, project = _settle(schedule.owner, merged, today)
    start = asked.get("start_on")
    # An occurrence on February 28 may still belong to a schedule anchored to the 31st.
    keep_rule = rule is not None and rule == _plain(schedule.repeat) and start in (None, schedule.next_start_on)
    if keep_rule:
        rule = schedule.repeat
    if start is not None and start < today:
        raise _invalid({"start_on": "in_the_past"})
    if start is None:
        start = schedule.next_start_on
        if start is not None and start < today:
            start = _on_or_after(rule, start, today) if rule else today
    if start is None and rule is not None:
        start = today
    values = asked["values"] if "values" in asked else schedule.values
    schedule.template, schedule.project = template, project
    schedule.template_name_en, schedule.template_name_ar = template.name_en, template.name_ar
    if not keep_rule:
        schedule.repeat = repeat.starting(rule, start) if rule is not None else None
    schedule.after_done_days = after
    if "ahead_days" in asked:
        schedule.ahead_days = asked["ahead_days"]
    schedule.values = _values(template.current_version.payload, values)
    schedule.next_start_on = start
    _plan_first(schedule.owner, schedule, today)


def _plain(rule):
    """A stored rule as it is asked for, so that a new start day gives it its own day of the month."""
    if rule is None:
        return None
    return {key: value for key, value in rule.items() if key != "day"}


def _resume(schedule, today):
    """On again, with no failures, from the first start day that has not passed. Refused while the reason it would
    pause for is still there."""
    if reason := why_not(schedule):
        raise Conflict("cannot_resume", {"reason": reason}, message_key=f"templates.schedule.cannot_resume.{reason}")
    start = schedule.next_start_on
    if start is None and (schedule.repeat is not None or schedule.last_root_id is None):
        start = today
    if start is not None and start < today:
        start = _on_or_after(schedule.repeat, start, today) if schedule.repeat else today
    schedule.state, schedule.pause_reason, schedule.failures = ON, "", 0
    schedule.next_start_on = start


@service_accounts.on_resume
def _start_again(account, viewer):
    """Those that came due while the account was paused, from the first day that has not passed."""
    left, waiting = [], {"owner": account, "state": PAUSED, "pause_reason": service_accounts.PAUSED}
    for schedule_id in Schedule.objects.filter(**waiting).order_by("id").values_list("id", flat=True):
        with transaction.atomic():
            rows = Schedule.objects.select_for_update(of=("self",)).select_related("owner", "template", "project")
            schedule = rows.filter(id=schedule_id, **waiting).first()
            if schedule is None:
                continue
            if reason := why_not(schedule):
                Schedule.objects.filter(id=schedule.id).update(pause_reason=reason, updated_at=timezone.now())
                _tell_of_pause(schedule, reason)
                left.append({"kind": "schedule", **_shown_to(viewer, schedule)})
                continue
            _resume(schedule, use.org_today())
            _timed(schedule)
            schedule.save()
            _log(schedule, account)
    return left


def _shown_to(viewer, schedule):
    if not _manages(viewer.id, schedule.project_id):
        return {"id": None, "name": None}
    seen = schedule.template_id and sharing.visible_to(viewer.id).filter(id=schedule.template_id).exists()
    return {"id": schedule.id, "name": _label(schedule, i18n.current_locale()) if seen else None}


@service_accounts.register_owned("templates")
def _own(account_id):
    return any(
        rows.exists()
        for rows in (
            Template.objects.filter(owner=account_id),
            Schedule.objects.filter(owner=account_id),
            TemplateRun.objects.filter(created_by=account_id),
        )
    )


class RunNowView(PzAPIView):
    """`POST template-schedules/{id}/run-now/`: make the next occurrence now, as the owner. It is made once: at its
    planned time nothing more happens."""

    access_rule = "signed_in"

    def post(self, request, schedule_id):
        with transaction.atomic():
            schedule = _reachable(request.user.id, schedule_id, lock=True)
            if schedule.state != ON or schedule.next_start_on is None:
                raise Conflict("nothing_to_make", message_key="templates.schedule.nothing_to_make")
            if schedule.owner_id != request.user.id:
                raise Refused("cannot_change_schedule", message_key="templates.schedule.cannot_change")
            if reason := why_not(schedule):
                pause(schedule, reason)
            else:
                start = schedule.next_start_on
                _start(schedule, start, use.org_today())
                _advance(schedule, start)
        if reason:
            raise Conflict("schedule_paused", {"reason": reason}, message_key=f"templates.schedule.pause.{reason}")
        return _answer(schedule, request)
