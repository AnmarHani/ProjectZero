# SPDX-License-Identifier: AGPL-3.0-only

"""Work that happens later: emails, reminders, time targets, automation.

    @jobs.handler("email.send")
    def send(payload): ...

    jobs.enqueue("email.send", {"email_id": str(email.id)})

Call `enqueue` in the transaction that causes the work, so that both are saved or neither is. A handler can run
twice for one job, for example after a restart, so a second run must do no harm. It has 15 minutes to finish.
Keep IDs in the payload, not content.
"""

import json
import re
import time
import uuid
from contextvars import ContextVar
from datetime import timedelta
from functools import partial

from django.db import connection, transaction
from django.utils import timezone

from projectzero.core import by_token, hooks
from projectzero.core.job_models import Job

RETRY_AFTER = [timedelta(minutes=minutes) for minutes in (1, 5, 30, 120, 720)]
STUCK_AFTER = timedelta(minutes=15)
KEEP_DONE = timedelta(days=30)
STOPPED = "Stopped before it was finished"

_handlers = {}
_local_kinds = ContextVar("local_job_kinds", default=frozenset())
_current_job = ContextVar("current_pz_job", default=None)


def current_job():
    """The durable occurrence behind a handler, including on retry. Never put payload data into logs."""
    return _current_job.get()


def handler(kind, merge=None):
    """Register the function that does jobs of this kind.

    `merge(queued_payload, new_payload)` gives the payload to keep when a job with the same `dedupe_key` is
    already waiting. Without it, the waiting payload is kept.
    """

    def register(fn):
        if kind in _handlers:
            raise ValueError(f"Jobs of kind {kind!r} already have a handler")
        _handlers[kind] = (fn, merge)
        return fn

    return register


def enqueue(kind, payload, *, run_at=None, dedupe_key=None, private=False, dispatch=True):
    """Save a job and return its ID. With a `dedupe_key`, at most one job with that key is waiting at a time."""
    merge = _handlers[kind][1]
    now = timezone.now()
    run_at = run_at or now
    via = by_token.via()
    with transaction.atomic(), connection.cursor() as cursor:
        # Django cannot write ON CONFLICT for an index with a condition. The update changes the date only, but it
        # locks the waiting row until we have merged into it. `xmax` is 0 in a row that was just inserted.
        cursor.execute(
            """
            INSERT INTO pz_core_job (id, created_at, updated_at, kind, payload, run_at, state, attempts,
                                     max_attempts, last_error, dedupe_key, depth, private, via)
            VALUES (%s, %s, %s, %s, %s, %s, 'queued', 0, 6, '', %s, 0, %s, %s)
            ON CONFLICT (dedupe_key) WHERE state = 'queued'
            DO UPDATE SET run_at = LEAST(pz_core_job.run_at, EXCLUDED.run_at), updated_at = EXCLUDED.updated_at
            RETURNING id, xmax = 0
            """,
            [
                uuid.uuid4(),
                now,
                now,
                kind,
                json.dumps(payload),
                run_at,
                dedupe_key,
                private,
                via and json.dumps(via),
            ],
        )
        job_id, is_new = cursor.fetchone()
        if merge and not is_new:
            job = Job.objects.get(id=job_id)
            job.payload = merge(job.payload, payload)
            job.save(update_fields=["payload"])
        if dispatch and run_at <= now and not _local_kinds.get():
            # If the message is lost, the row is still found within 15 seconds.
            transaction.on_commit(partial(_send, job_id), robust=True)
    return job_id


def _send(job_id):
    from projectzero.core.tasks import run_one_job

    run_one_job.delay(str(job_id))


def run_job(job_id):
    """Run one job if it is due and nobody else has it. Returns whether it ran."""
    return _run(_claim(id=job_id))


def run_due(seconds=60):
    """Run due jobs one by one, for about this long."""
    _release_stuck()
    end = time.monotonic() + seconds
    while time.monotonic() < end and _run(_claim()):
        pass


def run_local_batch(kinds, limit):
    """Run up to `limit` jobs of these kinds, keeping their follow-up batches off the broker."""
    kinds = frozenset(kinds)
    token = _local_kinds.set(kinds)
    try:
        _release_stuck(kind__in=kinds, limit=limit)
        for count in range(limit):
            if not _run(_claim(kind__in=kinds)):
                return count
        return limit
    finally:
        _local_kinds.reset(token)


def retry(job_id):
    """Queue a failed job again, as if it were new. Returns whether there was one."""
    return bool(
        Job.objects.filter(id=job_id, state=Job.State.FAILED).update(
            state=Job.State.QUEUED, dedupe_key=None, attempts=0, run_at=timezone.now(), updated_at=timezone.now()
        )
    )


def describe(error, *private_values):
    """The class and first line of an exception, without links and the values that the failed work was given."""
    text = without_links(str(error))
    for value in sorted(set(_texts(private_values)), key=len, reverse=True):
        text = text.replace(value, "…").replace(repr(value)[1:-1], "…")
    return f"{type(error).__name__}: {text.strip().partition(chr(10))[0]}"[:500]


def without_links(text):
    """A link can hold a secret, like that of an invitation."""
    return re.sub(r"https?://\S+", "…", text)


def _texts(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _texts(item)
    elif len(str(value)) > 2 and not isinstance(value, bool) and value is not None:
        yield str(value)


def _claim(**filters):
    now = timezone.now()
    with transaction.atomic():
        job = (
            Job.objects.select_for_update(skip_locked=True)
            .filter(state=Job.State.QUEUED, run_at__lte=now, **filters)
            .order_by("run_at")
            .first()
        )
        if job:
            job.state, job.started_at = Job.State.RUNNING, now
            job.save(update_fields=["state", "started_at", "updated_at"])
    return job


def _run(job):
    if job is None:
        return False
    token = _current_job.set(job)
    try:
        with by_token.job(job.via):
            _handlers[job.kind][0](job.payload)
    except Exception as error:
        _record_failure(job, describe(error, job.payload))
    else:
        _finish(job, state=Job.State.DONE, last_error="")
    finally:
        _current_job.reset(token)
    return True


def _record_failure(job, error):
    attempts = job.attempts + 1
    if attempts >= job.max_attempts:
        _finish(job, state=Job.State.FAILED, attempts=attempts, last_error=error)
        return
    wait = RETRY_AFTER[min(attempts, len(RETRY_AFTER)) - 1]
    # The key is dropped, because a newer job with the same key may be waiting by now.
    _finish(
        job,
        state=Job.State.QUEUED,
        attempts=attempts,
        last_error=error,
        run_at=timezone.now() + wait,
        dedupe_key=None,
    )


def _finish(job, **values):
    """Save the result, unless the job took too long and was given to another worker."""
    Job.objects.filter(id=job.id, state=Job.State.RUNNING, started_at=job.started_at).update(
        updated_at=timezone.now(), **values
    )


def _release_stuck(*, limit=None, **filters):
    """A job that still runs after 15 minutes was cut off, for example by a restart. That counts as a failure."""
    stuck = Job.objects.filter(state=Job.State.RUNNING, started_at__lt=timezone.now() - STUCK_AFTER, **filters)
    for job in stuck[:limit]:
        _record_failure(job, STOPPED)


def clean():
    hooks.call("clean_team_requests")
    Job.objects.filter(state=Job.State.DONE, updated_at__lt=timezone.now() - KEEP_DONE).delete()
