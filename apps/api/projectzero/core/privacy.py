# SPDX-License-Identifier: AGPL-3.0-only

"""The server calls nobody but the email relay, the sign-in provider, the backup target, the AI server and the apps an
admin has connected, and the list of our versions when an admin asks for it (`org/server/releases.py`).

Plane's usage metrics, its performance tracking and its check for a new version are not switched off but removed.
`tests/unit/test_no_telemetry.py` fails when a new release of Plane brings one of them back.
"""

from importlib import import_module

# The schedule of the removed usage metrics, which an earlier start may have left in the database.
METRICS_ENTRY = "push-instance-metrics"

# Asks the site of every link that a person adds for its title and icon.
SILENCED = ("plane.bgtasks.work_item_link_task.crawl_work_item_link_title",)


def _nothing(*args, **kwargs):
    """Takes the place of a task that would call another site."""


def silence(app):
    for name in SILENCED:
        import_module(name.rpartition(".")[0])
        # Celery keeps the first task of a name, so registering another one would change nothing.
        app.tasks[name].run = _nothing


def after_migrate(**kwargs):
    from django_celery_beat.models import PeriodicTask
    from plane.license.models import Instance

    PeriodicTask.objects.filter(name=METRICS_ENTRY).delete()
    Instance.objects.update(is_telemetry_enabled=False)
