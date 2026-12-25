# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""One occurrence of one rule. Only IDs and event metadata go on the work queue."""

from uuid import uuid4

from crum import impersonate
from django.db import OperationalError, transaction

from projectzero.auto import events, health, registry, rules
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule, Run
from projectzero.core import acting, audit, jobs
from projectzero.core.errors import PzError
from projectzero.core.job_models import Job
from projectzero.items import changes, query
from projectzero.org import access, automation_account

KIND = "auto.run"
MAX_DEPTH = 10
# How many runs one change may lead to, however few of them follow each other: every turn of a loop can start others.
MOST_IN_CHAIN = 200
TOO_WIDE = "chain_too_wide"

audit.register_action("request.automated", "request", keys=("kind",))


def is_too_wide(chain_id, depth):
    """Rules and flows count together. A rule that had nothing to do does not count."""
    if not depth:
        return False
    those = {"chain_id": chain_id, "depth__gt": 0}
    rules_run = Run.objects.filter(**those).exclude(outcome="skipped").count()
    return rules_run + FlowRun.objects.filter(**those).count() >= MOST_IN_CHAIN


def enqueue(rule, issue_id, *, occasion, chain_id=None, depth=0, event=None):
    """The occurrence identifies a particular transition, even if delivery is retried."""
    chain_id = chain_id or uuid4()
    occasion = occasion or f"event:{uuid4()}"
    payload = {
        "rule": str(rule.id),
        "version": rule.updated_at.isoformat(),
        "issue": str(issue_id),
        "occasion": occasion,
        "chain": str(chain_id),
        "depth": depth,
        "event": event or {},
    }
    if depth >= MAX_DEPTH:
        # Record the stop now. No more jobs may be put on the queue for this branch.
        run(payload)
        return None
    key = f"{KIND}:{rule.id}:{issue_id}:{occasion}"
    with transaction.atomic():
        job_id = jobs.enqueue(KIND, payload, dedupe_key=key, private=bool(rule.department_id))
        Job.objects.filter(id=job_id, chain_id=None).update(chain_id=chain_id, depth=depth, rule_id=rule.id)
    return job_id


def _execute(rule, issue_id, payload, chain, depth):
    if rule.state != "on" or (payload.get("version") and payload["version"] != rule.updated_at.isoformat()):
        return "skipped", None
    if depth >= MAX_DEPTH:
        return "stopped", "chain_too_long"
    if not rule.author.is_active:
        health.pause_for_owner(rule)
        return "skipped", None
    try:
        rules.guard(rule.author_id, rule.place)
    except PzError:
        return "failed", "author_lost_access"
    if rule.department_id:
        visible = registry.requests.rows(rule, rule.author_id).filter(pk=issue_id)
        item = visible.select_for_update(of=("self",)).first()
        if not item:
            # A broad department rule can match event types the author cannot open. Never penalize this.
            return "skipped", None
    else:
        item = (
            events.project_items()
            .select_for_update(of=("self",))
            .filter(id=issue_id, project_id=rule.project_id)
            .first()
        )
        if not item:
            return "failed", "target_gone"
        if not access.can_open(rule.author_id, item.id):
            return "failed", "author_lost_access"
    try:
        rules.check(rule, rule.author_id)
    except registry.Bad as bad:
        return "failed", "condition_unavailable" if bad.path.startswith("conditions") else "not_allowed"
    event = payload.get("event") or {}
    if event.get("kind") == "date_reached":
        from projectzero.auto import dates

        if not dates.still_due(rule, item.pk, event):
            return "skipped", None
    if rule.conditions:
        if rule.department_id:
            # rules.check has validated the conditions and field visibility on this department.
            if not query.matches(item.pk, rule.conditions, rule.author_id):
                return "skipped", None
        else:
            matched, ignored = query.apply(
                events.project_items().filter(id=item.id), rule.conditions, rule.author_id, rule.project_id
            )
            if ignored:
                return "failed", "condition_unavailable"
            if not matched.exists():
                return "skipped", None
    if is_too_wide(chain, depth):
        return "stopped", TOO_WIDE
    # A savepoint inside the chain keeps the connection usable when an action itself fails in SQL.
    shown_as = acting.shown_as(automation_account.account())
    with changes.chain(chain, depth, rule.id), events.reaction(chain, depth), shown_as, transaction.atomic():
        for params in rule.actions:
            spec = registry.get_action(params["kind"], rule.place)
            if not spec or not spec.run:
                raise registry.Bad("not_allowed")
            if rule.project_id:
                spec.run(rule, item, params)
                continue
            # A command may have changed the request or its readers. Reload before using the next action.
            target = registry.requests.rows(rule, rule.author_id).filter(pk=issue_id).first()
            if not target:
                raise registry.Bad("not_allowed")
            spec.check(params, rule.place, rule.author_id)
            with impersonate(rule.author):
                spec.run(rule, target, params)
            audit.record(
                "request.automated",
                actor=rule.author,
                department_id=rule.department_id,
                target_id=target.pk,
                rule_id=rule.pk,
                private=True,
                after={"kind": params["kind"]},
            )
    return "done", None


@jobs.handler(KIND)
@transaction.atomic
def run(payload):
    rule = Rule.objects.select_related("author").select_for_update(of=("self",)).filter(pk=payload["rule"]).first()
    if not rule:
        return
    # Lock the rule before testing for a duplicate so an interrupted job cannot repeat a committed action.
    issue_id = payload["issue"]
    current = jobs.current_job()
    occasion = payload.get("occasion") or (f"job:{current.id}" if current else None)
    if occasion and Run.objects.filter(rule=rule, issue_id=issue_id, occasion=occasion).exists():
        return
    depth, chain = payload.get("depth", 0), payload.get("chain") or uuid4()
    try:
        with transaction.atomic():
            outcome, error = _execute(rule, issue_id, payload, chain, depth)
    except OperationalError:
        raise  # Let the job queue retry transient database errors.
    except PzError as exc:
        outcome, error = "failed", exc.code[:64] if rule.department_id else "not_allowed"
    except registry.Bad:
        outcome, error = "failed", "not_allowed"
    except Exception:
        # A broken integration must never expose exception details or retain earlier writes.
        outcome, error = "failed", "run_failed"
    if error == TOO_WIDE and Run.objects.filter(chain_id=chain, rule=rule, error=error).exists():
        # Listed once for each rule, not once for every change that is still to come.
        return
    # Asked before this run is saved, because it would count as an earlier stop itself.
    is_first = outcome != "stopped" or health.is_first_stop(rule, chain)
    Run.objects.create(
        rule=rule, issue_id=issue_id, chain_id=chain, depth=depth, occasion=occasion, outcome=outcome, error=error
    )
    if is_first:
        health.record(rule, outcome, error)
