# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from projectzero.org import changes
from projectzero.org.models import Department
from projectzero.org.workspace import system_owner


class Command(BaseCommand):
    help = "Give every department its queue. Running it again changes nothing."

    def handle(self, **options):
        with changes.change(system_owner(), "queue projects"):
            pass  # Every change ends with `queues.ensure_missing`.
        waiting = Department.objects.filter(queue_project=None).order_by("code").values_list("code", flat=True)
        if waiting:
            raise CommandError(
                f"These departments have no queue, because a project uses their code: {', '.join(waiting)}. "
                "Give the project another identifier and run this again."
            )
        self.stdout.write(f"{Department.objects.count()} departments have their queue.")
