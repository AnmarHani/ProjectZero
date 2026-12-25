# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Running a flow, one step at a time.

A run holds tokens, each at a step it still has to do. A step waits until no other token can reach it any more, so where
branches meet it runs once. What a step does in our database is saved together with its row and its tokens: a worker
that dies in between has done nothing. A step that calls something outside is noted as running before the call, and is
never called twice."""

import logging
import time
import traceback
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import partial
from uuid import uuid4

from celery import shared_task
from crum import impersonate
from django.db import OperationalError, connection, transaction
from django.db.models import F, Q
from django.utils import timezone

from projectzero.auto import events, health, rules
from projectzero.auto.engine import MAX_DEPTH, TOO_WIDE, is_too_wide
from projectzero.auto.flow import check, steps, texts, values
from projectzero.auto.flow.context import LONGEST, Context
from projectzero.auto.flow.graph import EACH, Graph
from projectzero.auto.flow_models import Approval, FlowRun, Step
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import acting, i18n, jobs
from projectzero.core.errors import PzError
from projectzero.items import changes

logger = logging.getLogger("projectzero.flow")
JOB = "auto.flow"
WORK_SECONDS = 45
MOST_STEPS = 1000
MOST_ITEMS = 200
MOST_AT_ONCE = 20
SHOWN_INPUT = 64 * 1024
CHANGED = ("status", "tokens", "loops", "steps_used", "due_at", "updated_at")
Status = FlowRun.Status


def begin(version, node, *, source, author, event=None, issue_id=None, occasion=None, chain=None, **more):
    """Save a run and its first job. None when this occasion has started one already. `chain` is `(id, depth)`."""
    chain_id, depth = chain or (uuid4(), 0)
    given = {
        "version": version,
        "trigger_node": node,
        "source": source,
        "author": author,
        "event": event or {},
        "issue_id": issue_id,
        "chain_id": chain_id,
        "depth": depth,
        **more,
    }
    with transaction.atomic():
        stopped = _too_much(chain_id, depth)
        if stopped == TOO_WIDE:
            # Listed once for each flow, not once for every change that is still to come.
            if FlowRun.objects.filter(chain_id=chain_id, rule=version.rule, error=stopped).exists():
                return None
        if occasion is None:
            run = FlowRun.objects.create(rule=version.rule, **given)
        else:
            run, is_new = FlowRun.objects.get_or_create(rule=version.rule, occasion=occasion, defaults=given)
            if not is_new:
                return None
        if stopped:
            run.input = {}
            _Walk(run).end(Status.STOPPED, stopped)
        else:
            wake(run.id)
    return run


def _too_much(chain_id, depth):
    """Why automations that start each other may not go on, or None."""
    if depth >= MAX_DEPTH:
        return "chain_too_long"
    return TOO_WIDE if is_too_wide(chain_id, depth) else None


def wake(run_id, at=None, *, dispatch=True):
    key = f"{JOB}:{run_id}"
    jobs.enqueue(JOB, {"run": str(run_id)}, run_at=at, dedupe_key=key, private=True, dispatch=dispatch)


@jobs.handler(JOB)
def work(payload):
    run_id = payload["run"]
    with _alone(run_id) as mine:
        if not mine:
            wake(run_id, timezone.now() + timedelta(seconds=5))
            return
        stop_at = time.monotonic() + WORK_SECONDS
        while _go_on_or_end(run_id):
            if time.monotonic() > stop_at:
                wake(run_id)
                return


@contextmanager
def _alone(run_id):
    """One worker for each run, also while a step calls something outside and no row is locked."""
    key = ["pz_auto_flow", str(run_id)]
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtext(%s), hashtext(%s))", key)
        [mine] = cursor.fetchone()
    try:
        yield mine
    finally:
        if mine:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(hashtext(%s), hashtext(%s))", key)


def _locked(run_id):
    rows = FlowRun.objects.select_for_update(of=("self",)).select_related("rule", "author__profile", "version")
    return rows.filter(id=run_id).first()


def _go_on_or_end(run_id):
    """What breaks once would break again each time, so it ends the run. Only the database may ask for another try."""
    try:
        return _go_on(run_id)
    except OperationalError:
        raise
    except Exception as error:
        _log(error)
    with transaction.atomic():
        run = _locked(run_id)
        if run and run.is_open:
            run.input = run.input or {}
            _Walk(run).end(Status.FAILED, "run_failed")
    return False


def _go_on(run_id):
    """Do one step. Returns whether there may be more to do now."""
    with transaction.atomic():
        run = _locked(run_id)
        if not run or not run.is_open:
            return False
        walk = _Walk(run)
        if not walk.author_may():
            run.input = run.input or {}
            walk.end(Status.FAILED, "author_lost_access")
            return False
        if run.input is None and not walk.load():
            run.delete()
            return False
        if run.status == Status.WAITING and not run.tokens and not walk.first():
            return False
        call = walk.do()
        if run.is_open:
            run.save(update_fields=CHANGED)
    if callable(call):
        token, result = call()
        with transaction.atomic():
            if (run := _locked(run_id)) and run.is_open:
                walk = _Walk(run)
                walk.called(token, result)
                if run.is_open:
                    run.save(update_fields=CHANGED)
        return True
    return call


class _Walk:
    def __init__(self, run):
        self.run, self.graph = run, Graph(run.version.graph)
        self.allowed = self.graph.needed_for(run.until) if run.until else None

    def author_may(self):
        if not self.run.author.is_active:
            return False
        try:
            rules.guard(self.run.author_id, self.run.rule.place)
        except PzError:
            return False
        return True

    def load(self):
        """What the trigger gives, as the author sees it. A run about something they may not see leaves no trace."""
        node = self.graph.nodes[self.run.trigger_node]
        spec = steps.get(node["kind"])
        with impersonate(self.run.author):
            output = spec and spec.load(Context(self.run, node), self.run.event)
        if output is None:
            return False
        self.run.input = values.clip(output)
        self.run.save(update_fields=["input", "updated_at"])
        return True

    def first(self):
        """Begin, or stay in line while enough runs of this flow are busy."""
        run = self.run
        rule = Rule.objects.select_for_update(no_key=True).get(id=run.rule_id)
        if run.source != "test":
            if rule.state != "on":
                self.end(Status.CANCELLED)
                return False
            if FlowRun.objects.filter(rule=rule, status=Status.RUNNING).count() >= MOST_AT_ONCE:
                wake(run.id, timezone.now() + timedelta(seconds=30))
                return False
        run.status = Status.RUNNING
        self._follow({"node": run.trigger_node, "path": ""}, steps.NEXT)
        return True

    def do(self):
        """The next step. True when it is done, False when nothing can be done now, or what is to be called."""
        now, run = timezone.now(), self.run
        token = next((each for each in run.tokens if self._is_ready(each, now)), None)
        if token is None:
            return self._rest()
        run.status, run.due_at = Status.RUNNING, None
        if now > run.started_at + LONGEST + timedelta(days=1):
            return self.end(Status.FAILED, "wait_too_long")
        row = Step.objects.filter(id=token["step"]).first() if token.get("step") else None
        if token.get("calling"):
            # Whoever made this call died before the answer came. It may have worked, so it is not made again.
            return self._failed(token, row, Bad("interrupted"))
        if "turn" in token:
            return self._next_turn(token, row)
        node = self.graph.nodes[token["node"]]
        spec = steps.get(node["kind"])
        context = Context(run, node, token["path"])
        if row:
            context.step = row
            return self._try(token, row, partial(spec.resume, context, row))
        run.steps_used += 1
        if run.steps_used > MOST_STEPS:
            return self.end(Status.FAILED, "too_many_steps_run")
        row = Step.objects.create(run=run, node=node["id"], path=token["path"], attempt=token.get("attempt", 0))
        if node["off"]:
            output = context.output(token["from"]) if token.get("from") else None
            return self._settle(token, row, steps.Done(output, _through(spec)))
        context.step = row
        return self._start(token, row, node, spec, context)

    def _start(self, token, row, node, spec, context):
        try:
            with transaction.atomic(), impersonate(self.run.author):
                if not spec:
                    raise Bad("unknown_step")
                if why := spec.available and spec.available(self.run.author_id, context.place):
                    raise Bad(why)
                params = check.finished(spec, node, context.place, self.run.author_id, context.find)
        except OperationalError:
            raise
        except Exception as error:
            return self._failed(token, row, error)
        row.input = values.clip(params, SHOWN_INPUT)
        if self.run.preview and spec.effect != steps.NONE:
            return self._try(token, row, partial(self._preview, spec, context, params))
        if spec.effect != steps.OUTSIDE:
            return self._try(token, row, partial(spec.run, context, params))
        row.save()
        token.update(calling=True, step=str(row.id))
        return partial(self._call, token, spec, context, params)

    @staticmethod
    def _preview(spec, context, params):
        if spec.preview:
            return spec.preview(context, params)
        return steps.Done({"_preview": True, **params}, _through(spec))

    def _try(self, token, row, step):
        """A step in our own database: all of it is saved, or none."""
        run = self.run
        try:
            # A savepoint inside the chain keeps the connection usable when the step fails in SQL.
            with changes.chain(run.chain_id, run.depth, run.rule_id), events.reaction(run.chain_id, run.depth):
                with (
                    transaction.atomic(),
                    impersonate(run.author),
                    acting.shown_as(run.shown((row.input or {}).get("shown_as"))),
                ):
                    result = _checked(step())
        except OperationalError:
            raise  # Let the job queue try again.
        except Exception as error:
            return self._failed(token, row, error)
        return self._settle(token, row, result)

    def _call(self, token, spec, context, params):
        try:
            with impersonate(self.run.author):
                return token, _checked(spec.run(context, params))
        except Exception as error:
            return token, error

    def called(self, token, result):
        """Save what a call outside gave."""
        token = next(each for each in self.run.tokens if each.get("step") == token["step"])
        row = Step.objects.get(id=token["step"])
        del token["calling"], token["step"]
        if not isinstance(result, Exception):
            self._settle(token, row, result)
            return
        retry = self.graph.nodes[token["node"]]["retry"]
        if row.attempt < retry["times"]:
            self._note(row, result)
            token["attempt"] = row.attempt + 1
            token["due"] = (timezone.now() + timedelta(seconds=retry["seconds"])).isoformat()
            return
        self._failed(token, row, result)

    def _is_ready(self, token, now):
        if token.get("due"):
            return datetime.fromisoformat(token["due"]) <= now
        others = [each for each in self.run.tokens if each is not token]
        if "turn" in token:
            inner = _turn_path(token)
            return not any(f"{each['path']}/".startswith(f"{inner}/") for each in others)
        return not any(
            each["path"] == token["path"] and token["node"] in self.graph.reach(each["node"], into_loops=False)
            for each in others
        )

    def _rest(self):
        """Nothing can go on now: the run is over, or it waits for a time or an answer."""
        run = self.run
        if not run.tokens:
            return self.end(Status.DONE)
        due = min((datetime.fromisoformat(each["due"]) for each in run.tokens if each.get("due")), default=None)
        if due is None:
            return self.end(Status.FAILED, "run_failed")
        run.status, run.due_at = Status.WAITING, due
        wake(run.id, due)
        next_in_line(run.rule_id)
        return False

    def _settle(self, token, row, result):
        now = timezone.now()
        match result:
            case steps.Wait(until, output):
                row.status, row.due_at, row.output = Step.Status.WAITING, until, output
                row.save()
                token.update(step=str(row.id), due=until.isoformat())
                return True
            case steps.Each(items):
                row.output = {"items": items, "count": len(items)}
                row.save()
                token.update(step=str(row.id), turn=-1)
                self.run.loops[f"{token['node']}|{token['path']}"] = []
                return True
            case steps.End(failed, message):
                row.status, row.finished_at, row.output = Step.Status.DONE, now, {"message": message}
                row.save()
                return self.end(Status.FAILED if failed else Status.DONE, "stopped_here" if failed else None)
        row.output, row.port = result.output, result.port
        row.status, row.finished_at, row.due_at = Step.Status.DONE, now, None
        row.save()
        return self._follow(token, result.port)

    def _next_turn(self, token, row):
        key = f"{token['node']}|{token['path']}"
        last, count = self.run.loops[key], row.output["count"]
        token["turn"] += 1
        if token["turn"] < count:
            last.append(None)
            path = _turn_path(token)
            for node in self.graph.after(token["node"], EACH):
                if self.allowed is None or node in self.allowed:
                    self.run.tokens.append({"node": node, "path": path})
            return True
        del self.run.loops[key]
        paths = {_turn_path({**token, "turn": turn}): node for turn, node in enumerate(last) if node}
        rows = Step.objects.filter(run=self.run, path__in=paths).order_by("attempt")
        outputs = {each.path: each.output for each in rows if paths[each.path] == each.node}
        most = values.MOST_DATA // max(count, 1) - 100
        results = [
            values.clip(outputs.get(_turn_path({**token, "turn": turn})), most) if node else None
            for turn, node in enumerate(last)
        ]
        return self._settle(token, row, steps.Done({"count": count, "results": results}, "done"))

    def _follow(self, token, port):
        """Leave a step through a port. None ends the branch."""
        run = self.run
        run.tokens = [each for each in run.tokens if each is not token]
        if port is None:
            return True
        above, _, turn = token["path"].rpartition("/")
        if turn:
            loop, _, number = turn.partition(":")
            run.loops[f"{loop}|{above}"][int(number)] = token["node"]
        for node in self.graph.after(token["node"], port):
            there = {"node": node, "path": token["path"]}
            # Two branches that arrive at the same step are one.
            if any(each["node"] == node and each["path"] == token["path"] for each in run.tokens):
                continue
            if self.allowed is None or node in self.allowed and token["node"] != run.until:
                run.tokens.append({**there, "from": token["node"]})
        return True

    def _note(self, row, error):
        if not isinstance(error, Bad | PzError):
            _log(error)
        row.error, row.error_text = texts.told(error, self.run.author)
        row.status, row.finished_at = Step.Status.FAILED, timezone.now()
        row.save()

    def _failed(self, token, row, error):
        node, spec = self.graph.nodes[token["node"]], self.graph.specs[token["node"]]
        for key in ("calling", "step", "due", "turn"):
            token.pop(key, None)
        self._note(row, error)
        # A step that always has a way out for failures takes it as soon as something follows there.
        has_way = bool(spec) and steps.ERROR in spec.ports and self.graph.after(node["id"], steps.ERROR)
        if not spec or node["on_error"] == "stop" and not has_way:
            return self.end(Status.FAILED, row.error)
        if node["on_error"] == "path" or has_way:
            message = texts.error(row.error, row.error_text, i18n.locale_of(self.run.author))["message"]
            told = getattr(error, "output", None) or {}
            row.output, row.port = values.clip({**told, "code": row.error, "message": message}), steps.ERROR
        else:
            # The last way out is the careful one: "no", "else", "late".
            row.output, row.port = {}, next((port for port in reversed(spec.ports) if port != steps.ERROR), None)
        row.save()
        return self._follow(token, row.port)

    def end(self, status, error=None):
        run, now = self.run, timezone.now()
        run.status, run.error, run.finished_at, run.due_at = status, error, now, None
        run.tokens, run.loops = [], {}
        run.save()
        rows = Step.objects.filter(run=run, finished_at=None)
        Approval.objects.filter(step__in=rows, closed_at=None).update(closed_at=now)
        cut_off = {"status": Step.Status.FAILED, "error": "cancelled"}
        rows.update(finished_at=now, **({"status": Step.Status.DONE} if status == Status.DONE else cut_off))
        if run.source != "test" and status != Status.CANCELLED:
            rule = Rule.objects.select_for_update(no_key=True).select_related("author").get(id=run.rule_id)
            # How an earlier version ends says nothing about what is live now, or about whoever published that.
            counts = rule.state == "on" and rule.live_id == run.version_id
            if counts and (status != Status.STOPPED or health.is_first_stop(rule, run.chain_id, besides=run.pk)):
                health.record(rule, status, error)
        next_in_line(run.rule_id)
        return False


def _log(error):
    """Where it broke, for whoever runs the server. Never its text, which can hold what people wrote or a secret."""
    trace = "".join(traceback.format_tb(error.__traceback__))
    logger.error("A step of a flow failed: %s\n%s", type(error).__name__, trace)


def _checked(result):
    """The result as it is stored. What cannot be stored is an error of the step."""
    match result:
        case steps.Each(items) if len(items) > MOST_ITEMS:
            raise Bad("too_many_items")
        case steps.Each(items):
            return steps.Each(values.storable(items))
        case steps.Done(output) | steps.Wait(_, output):
            return result._replace(output=values.clip(output))
        case steps.End():
            return result
    return steps.Done(values.clip(result))


def _through(spec):
    """The way past a step that does nothing: it is not there, or nothing is in its way."""
    if spec and EACH in spec.ports:
        return "done"
    return next(iter(spec.ports), None) if spec else steps.NEXT


def _turn_path(token):
    return f"{token['path']}/{token['node']}:{token['turn']}".lstrip("/")


def next_in_line(rule_id):
    waiting = FlowRun.objects.filter(rule=rule_id, status=Status.WAITING, tokens=[]).order_by("started_at", "id")
    if run_id := waiting.values_list("id", flat=True).first():
        wake(run_id)


def cancel(run_id):
    """Stop a run between two steps. Returns whether it was still going on."""
    with transaction.atomic():
        run = _locked(run_id)
        if not run or not run.is_open:
            return False
        run.input = {} if run.input is None else run.input
        _Walk(run).end(Status.CANCELLED)
    return True


@shared_task
def sweep():
    """Once a minute: the runs whose job was lost."""
    now = timezone.now()
    lost = (
        Q(status=Status.WAITING, due_at__lt=now - timedelta(minutes=1))
        | Q(status=Status.WAITING, due_at=None, updated_at__lt=now - timedelta(minutes=2))
        | Q(status=Status.RUNNING, updated_at__lt=now - timedelta(minutes=20))
    )
    rows = FlowRun.objects.filter(lost, status__in=FlowRun.OPEN).order_by(F("due_at").asc(nulls_last=True))
    for run_id in rows.values_list("id", flat=True)[:500]:
        wake(run_id, dispatch=False)
