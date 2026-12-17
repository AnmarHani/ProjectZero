# SPDX-License-Identifier: AGPL-3.0-only

"""The server calls nobody but the email relay, the sign-in provider, the backup target and the AI server."""

from importlib import import_module

METRICS_ENTRY = "push-instance-metrics"

# Tasks of Plane that call other sites: usage metrics, and the title and icon of every link a person adds.
SILENCED = (
    "plane.license.bgtasks.telemetry_metrics.push_instance_metrics",
    "plane.bgtasks.work_item_link_task.crawl_work_item_link_title",
)


def _nothing(*args, **kwargs):
    """Takes the place of a task that would call another site."""


def silence(app):
    app.conf.beat_schedule.pop(METRICS_ENTRY, None)
    for name in SILENCED:
        import_module(name.rpartition(".")[0])
        # Celery keeps the first task of a name, so registering another one would change nothing.
        app.tasks[name].run = _nothing


def after_migrate(**kwargs):
    """The scheduler copies its entries into the database, where the one of an earlier start may still be."""
    from django_celery_beat.models import PeriodicTask
    from plane.license.models import Instance

    PeriodicTask.objects.filter(name=METRICS_ENTRY).delete()
    Instance.objects.update(is_telemetry_enabled=False)
