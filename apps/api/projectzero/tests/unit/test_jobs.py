# SPDX-License-Identifier: AGPL-3.0-only

import threading
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job, TaskFailure

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("jobs")]

SECRET = "salary of Huda\nis 4200"


@pytest.fixture(autouse=True)
def handlers(monkeypatch):
    monkeypatch.setattr(jobs, "_handlers", {})


@pytest.fixture
def ran():
    """The payloads handled by the job kind "note"."""
    seen = []
    jobs.handler("note")(seen.append)
    return seen


def make_due(job_id):
    Job.objects.filter(id=job_id).update(run_at=timezone.now())


def test_a_due_job_runs_once(ran):
    job_id = jobs.enqueue("note", {"n": 1})
    jobs.run_due()
    jobs.run_due()
    assert jobs.run_job(job_id) is False
    assert ran == [{"n": 1}]
    assert Job.objects.get(id=job_id).state == Job.State.DONE


def test_a_later_job_waits(ran):
    job_id = jobs.enqueue("note", {}, run_at=timezone.now() + timedelta(hours=1))
    jobs.run_due()
    assert jobs.run_job(job_id) is False
    assert ran == []


def test_jobs_run_in_the_order_they_are_due(ran):
    now = timezone.now()
    jobs.enqueue("note", {"n": 2}, run_at=now - timedelta(minutes=1))
    jobs.enqueue("note", {"n": 1}, run_at=now - timedelta(minutes=2))
    jobs.run_due()
    assert [payload["n"] for payload in ran] == [1, 2]


def test_a_job_is_sent_to_the_worker_when_its_cause_is_saved(ran, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(jobs, "_send", jobs.run_job)
    with django_capture_on_commit_callbacks(execute=True):
        jobs.enqueue("note", {"n": 1})
        jobs.enqueue("note", {"n": 2}, run_at=timezone.now() + timedelta(hours=1))
        assert ran == []
    assert ran == [{"n": 1}]


def test_an_unknown_kind_is_refused_when_it_is_queued():
    with pytest.raises(KeyError):
        jobs.enqueue("typo", {})


class TestFailure:
    @pytest.fixture
    def failing(self):
        @jobs.handler("broken")
        def broken(payload):
            raise ValueError(f"cannot use {payload['text']}")

        return jobs.enqueue("broken", {"text": SECRET, "list": [{"deep": "Huda"}]})

    def test_it_is_tried_again_five_times_and_then_given_up(self, failing):
        waits = []
        for _ in range(5):
            jobs.run_due()
            job = Job.objects.get(id=failing)
            assert job.state == Job.State.QUEUED
            waits.append(round((job.run_at - timezone.now()).total_seconds() / 60))
            make_due(failing)
        assert waits == [1, 5, 30, 120, 720]

        jobs.run_due()
        job.refresh_from_db()
        assert (job.state, job.attempts) == (Job.State.FAILED, 6)

    def test_the_error_is_kept_without_the_payload(self, failing):
        jobs.run_due()
        assert Job.objects.get(id=failing).last_error == "ValueError: cannot use …"

    def test_an_admin_can_queue_it_again(self, failing):
        assert jobs.retry(failing) is False
        Job.objects.filter(id=failing).update(state=Job.State.FAILED, attempts=6)
        assert jobs.retry(failing) is True
        job = Job.objects.get(id=failing)
        assert (job.state, job.attempts) == (Job.State.QUEUED, 0)

    def test_a_job_that_was_cut_off_counts_as_failed_and_runs_again(self, ran):
        job_id = jobs.enqueue("note", {})
        old = jobs._claim(id=job_id)
        jobs.run_due()
        assert ran == []

        Job.objects.filter(id=job_id).update(started_at=timezone.now() - timedelta(minutes=16))
        jobs.run_due()
        job = Job.objects.get(id=job_id)
        assert (job.state, job.attempts) == (Job.State.QUEUED, 1)

        # The first worker was only slow. Its result no longer counts.
        jobs._finish(old, state=Job.State.DONE)
        job.refresh_from_db()
        assert job.state == Job.State.QUEUED


class TestOneJobPerKey:
    def test_the_waiting_job_takes_in_the_new_one(self):
        seen = []
        jobs.handler("changed", merge=lambda old, new: {"columns": sorted({*old["columns"], *new["columns"]})})(
            seen.append
        )
        later = timezone.now() + timedelta(minutes=5)
        first = jobs.enqueue("changed", {"columns": ["name"]}, dedupe_key="item-1", run_at=later)
        assert jobs.enqueue("changed", {"columns": ["state"]}, dedupe_key="item-1", run_at=later) == first
        assert jobs.enqueue("changed", {"columns": ["x"]}, dedupe_key="item-2", run_at=later) != first
        assert Job.objects.get(id=first).payload == {"columns": ["name", "state"]}

    def test_without_a_merge_function_the_first_payload_stays_and_the_earlier_time_wins(self, ran):
        later = timezone.now() + timedelta(minutes=5)
        first = jobs.enqueue("note", {"n": 1}, dedupe_key="k", run_at=later)
        sooner = later - timedelta(minutes=3)
        jobs.enqueue("note", {"n": 2}, dedupe_key="k", run_at=sooner)
        job = Job.objects.get(id=first)
        assert (job.payload, job.run_at) == ({"n": 1}, sooner)

    def test_a_finished_job_does_not_block_the_next_one(self, ran):
        first = jobs.enqueue("note", {"n": 1}, dedupe_key="k")
        jobs.run_due()
        second = jobs.enqueue("note", {"n": 2}, dedupe_key="k")
        assert second != first
        jobs.run_due()
        assert ran == [{"n": 1}, {"n": 2}]

    def test_a_job_that_fails_while_a_newer_one_waits_is_still_tried_again(self):
        @jobs.handler("broken")
        def broken(payload):
            if payload["n"] == 1:
                jobs.enqueue("broken", {"n": 2}, dedupe_key="k", run_at=timezone.now() + timedelta(hours=1))
                raise ValueError

        first = jobs.enqueue("broken", {"n": 1}, dedupe_key="k")
        jobs.run_due()
        assert Job.objects.filter(state=Job.State.QUEUED).count() == 2
        assert Job.objects.get(id=first).attempts == 1


@pytest.mark.django_db(transaction=True)
def test_two_workers_never_run_the_same_job():
    seen, lock = [], threading.Lock()

    @jobs.handler("note")
    def note(payload):
        with lock:
            seen.append(payload["n"])

    Job.objects.bulk_create(Job(kind="note", payload={"n": n}) for n in range(40))
    barrier = threading.Barrier(4)

    def work():
        try:
            barrier.wait()
            jobs.run_due()
        finally:
            connection.close()

    workers = [threading.Thread(target=work) for _ in range(4)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    assert sorted(seen) == list(range(40))


def test_done_jobs_are_deleted_after_30_days(ran):
    old, new, failed = (jobs.enqueue("note", {}) for _ in range(3))
    long_ago = timezone.now() - timedelta(days=31)
    Job.objects.filter(id=old).update(state=Job.State.DONE, updated_at=long_ago)
    Job.objects.filter(id=new).update(state=Job.State.DONE)
    Job.objects.filter(id=failed).update(state=Job.State.FAILED, updated_at=long_ago)
    jobs.clean()
    assert set(Job.objects.values_list("id", flat=True)) == {new, failed}


class TestCelery:
    def test_plane_tasks_that_fail_are_listed_without_their_arguments(self):
        from plane.celery import app

        @app.task(name="plane.tests.fails")
        def fails(text, *, name):
            raise RuntimeError(f"{name} has {text}")

        @app.task(name="projectzero.tests.fails")
        def ours():
            raise RuntimeError

        try:
            fails.apply(args=[SECRET], kwargs={"name": "Huda"})
            ours.apply()
        finally:
            del app.tasks["plane.tests.fails"], app.tasks["projectzero.tests.fails"]
        failure = TaskFailure.objects.get()
        assert (failure.task_name, failure.error) == ("plane.tests.fails", "RuntimeError: … has …")

    def test_the_schedule_names_real_tasks_and_reaches_planes_scheduler(self):
        from django_celery_beat.models import PeriodicTask
        from django_celery_beat.schedulers import ModelEntry
        from plane.celery import app

        app.loader.import_default_modules()
        ours = {name: entry for name, entry in app.conf.beat_schedule.items() if name.startswith("pz-")}
        assert set(ours) == {
            "pz-run-due-jobs",
            "pz-clean-jobs",
            "pz-auto-prune-runs",
            "pz-auto-dates",
            "pz-auto-flows",
            "pz-auto-timers",
            "pz-projector-reconcile",
            "pz-meetings-tick",
            "pz-personal-calendly",
            "pz-templates-schedules",
            "pz-time-tick",
            "pz-approval-targets",
            "pz-request-files",
            "pz-forms-upkeep",
            "pz-forms-google",
            "pz-check-releases",
        }
        for name, entry in ours.items():
            assert entry["task"] in app.tasks
            ModelEntry.from_entry(name, app=app, **entry)
        saved = PeriodicTask.objects.get(name="pz-run-due-jobs")
        assert (saved.schedule.run_every, saved.expire_seconds) == (timedelta(seconds=15), 15)
        saved = PeriodicTask.objects.get(name="pz-meetings-tick")
        assert (saved.schedule.run_every, saved.expire_seconds) == (timedelta(minutes=15), 900)
