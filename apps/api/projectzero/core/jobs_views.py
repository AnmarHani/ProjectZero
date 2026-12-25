# SPDX-License-Identifier: AGPL-3.0-only

"""What failed in the background, and how old the last backup is.

A job is told by its kind and by a sentence about the class of its error. What it was about, for whom, and the error
itself stay in the database. A failed email is on the Email page and is not listed here as well.
"""

from datetime import timedelta

from django.conf import settings
from django.db.models import Min, Q
from django.utils import timezone
from rest_framework.response import Response

from projectzero.core import hooks, i18n, jobs
from projectzero.core.errors import NotFound
from projectzero.core.job_models import Job, TaskFailure
from projectzero.core.mail import settings as mail
from projectzero.core.models import BackupRun
from projectzero.core.permissions import ORG_JOBS_READ, ORG_SETTINGS_MANAGE, ORGANIZATION
from projectzero.core.views import PzAPIView

# More than a person reads.
MOST = 100
# A job that failed once often works the next time. This many failures in a row are worth a banner.
KEEPS_FAILING = 2
BACKUP_IS_OLD = timedelta(hours=26)
# The worker looks for due jobs every few seconds. If none has begun for so long while one is due, it is not running.
STANDS_STILL = timedelta(minutes=10)

# Class of an error -> what it means. The others are "unknown".
MEANS = {
    "DoesNotExist": "gone",
    "ObjectDoesNotExist": "gone",
    "NoSuchKey": "gone",
    "TimeoutError": "too_slow",
    "Timeout": "too_slow",
    "ConnectTimeout": "too_slow",
    "ReadTimeout": "too_slow",
    "ConnectTimeoutError": "too_slow",
    "ReadTimeoutError": "too_slow",
    "SoftTimeLimitExceeded": "too_slow",
    "TimeLimitExceeded": "too_slow",
    "ConnectionError": "not_reachable",
    "ConnectionRefusedError": "not_reachable",
    "ConnectionResetError": "not_reachable",
    "EndpointConnectionError": "not_reachable",
    "gaierror": "not_reachable",
    "OperationalError": "not_reachable",
    "WorkerLostError": "stopped",
    jobs.STOPPED: "stopped",
}

# Plane's tasks by their file. A text for each of them would tell an admin no more.
TASKS = {
    "analytic_plot_export": "export",
    "cleanup_task": "clean_up",
    "copy_s3_object": "files",
    "deletion_task": "deletion",
    "email_notification_task": "email",
    "export_task": "export",
    "exporter_expired_task": "clean_up",
    "file_asset_task": "clean_up",
    "forgot_password_task": "email",
    "issue_activities_task": "history",
    "issue_automation_task": "automatic_closing",
    "issue_description_version_sync": "history",
    "issue_description_version_task": "history",
    "issue_version_sync": "history",
    "magic_link_code_task": "email",
    "notification_task": "notices",
    "page_transaction_task": "pages",
    "page_version_task": "pages",
    "project_add_user_email_task": "email",
    "recent_visited_task": "recent",
    "storage_metadata_task": "files",
    "user_activation_email_task": "email",
    "user_deactivation_email_task": "email",
    "user_email_update_task": "email",
}


def _jobs():
    listed = [str(id) for id in mail.failures().values_list("id", flat=True)]
    return Job.objects.filter(Q(payload__email__isnull=True) | ~Q(payload__email__in=listed))


def _failed_jobs():
    return _jobs().filter(state=Job.State.FAILED)


def _kind_label(kind, locale):
    """Of a job of ours, or of a task of Plane's by its full name."""
    texts, file = i18n.catalogue(locale, "jobs"), kind.split(".")[-2:][0]
    return texts.get(f"kind.{kind}") or texts[f"kind.{TASKS.get(file, 'other')}"]


def _explanation(error, locale):
    return i18n.t(f"jobs.{MEANS.get(error.partition(':')[0], 'unknown')}", locale)


def _job_row(job, may_retry, locale):
    row = {"id": job.id, "source": "job", "failed_at": job.updated_at, "can_retry": may_retry}
    if job.private:
        # Why it failed would tell something about the task, such as that it is gone.
        reminder = {"kind": "reminder", "kind_label": i18n.t("jobs.kind.reminder", locale)}
        return row | reminder | {"attempts": None, "explanation": None}
    return row | {
        "kind": job.kind,
        "kind_label": _kind_label(job.kind, locale),
        "attempts": job.attempts,
        "explanation": _explanation(job.last_error, locale),
    }


def _task_row(failure, locale):
    return {
        "id": failure.id,
        "source": "task",
        "kind": failure.task_name,
        "kind_label": _kind_label(failure.task_name, locale),
        "failed_at": failure.failed_at,
        "attempts": 1,
        "explanation": f"{_explanation(failure.error, locale)} {i18n.t('jobs.cannot_retry', locale)}",
        "can_retry": False,
    }


class FailedJobsView(PzAPIView):
    """Our jobs that have given up, and Plane's tasks that failed."""

    access_rule = ORG_JOBS_READ

    def get(self, request):
        locale, failed, tasks = i18n.locale_of(request.user), _failed_jobs(), TaskFailure.objects.all()
        may_retry = hooks.call("can", request.user.id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True}, default=False)
        rows = [
            *(_job_row(job, may_retry, locale) for job in failed.order_by("-updated_at")[:MOST]),
            *(_task_row(failure, locale) for failure in tasks.order_by("-failed_at")[:MOST]),
        ]
        rows.sort(key=lambda row: row["failed_at"], reverse=True)
        return Response({"results": rows[:MOST], "total": failed.count() + tasks.count()})


class JobRetryView(PzAPIView):
    access_rule = ORG_SETTINGS_MANAGE

    def post(self, request, job_id):
        if not (_failed_jobs().filter(id=job_id).exists() and jobs.retry(job_id)):
            raise NotFound()
        return Response({"queued": 1})


class JobsSummaryView(PzAPIView):
    """For the banner in the settings, which goes away when the last job that kept failing has worked. `waiting_since`
    is set while nothing works on the jobs at all."""

    access_rule = ORG_JOBS_READ

    def get(self, request):
        failed, tasks = _failed_jobs(), TaskFailure.objects.all()
        first = [failed.aggregate(at=Min("updated_at"))["at"], tasks.aggregate(at=Min("failed_at"))["at"]]
        is_retried = Q(state__in=(Job.State.QUEUED, Job.State.RUNNING), attempts__gte=KEEPS_FAILING)
        return Response(
            {
                "failed": failed.count() + tasks.count(),
                "oldest_failed_at": min(filter(None, first), default=None),
                "failing_repeatedly": _jobs().filter(Q(state=Job.State.FAILED) | is_retried).exists(),
                "waiting_since": _waiting_since(),
            }
        )


def _waiting_since():
    """Since when the oldest job that is due waits, if no job has begun lately."""
    earlier = timezone.now() - STANDS_STILL
    if Job.objects.filter(started_at__gt=earlier).exists():
        return None
    return Job.objects.filter(state=Job.State.QUEUED, run_at__lt=earlier).aggregate(at=Min("run_at"))["at"]


def backups():
    """How old the last backup is and what is wrong with the backups, also for the page about the server."""
    now = timezone.now()

    def last(kind, **only):
        runs = BackupRun.objects.filter(kind=kind, finished_at__isnull=False, **only)
        return runs.order_by("-finished_at").first()

    def shown(run):
        if run is None:
            return None
        hours = (now - run.finished_at) // timedelta(hours=1)
        return {"finished_at": run.finished_at, "ok": run.ok, "age_hours": hours}

    newest, newest_good = last(BackupRun.Kind.BACKUP), last(BackupRun.Kind.BACKUP, ok=True)
    # The most urgent one. `last_backup` and `target_set` tell the rest.
    warning = None
    if newest and not newest.ok:
        warning = "failed"
    elif newest_good is None or now - newest_good.finished_at > BACKUP_IS_OLD:
        warning = "stale"
    elif not settings.PZ_BACKUP_TARGET:
        warning = "no_target"
    return {
        "last_backup": shown(newest),
        "last_restore_test": shown(last(BackupRun.Kind.RESTORE_TEST)),
        "target_set": bool(settings.PZ_BACKUP_TARGET),
        "encrypted": settings.PZ_BACKUP_ENCRYPTED,
        "warning": warning,
    }


class BackupsView(PzAPIView):
    access_rule = ORG_JOBS_READ

    def get(self, request):
        return Response(backups())
