# SPDX-License-Identifier: AGPL-3.0-only

from plane.license.management.commands.register_instance import Command as PlanesCommand
from plane.license.models import Instance


class Command(PlanesCommand):
    help = "Register the instance without asking GitHub for the newest version"

    def check_for_latest_version(self, fallback_version):
        return fallback_version

    def handle(self, *args, **options):
        super().handle(*args, **options)
        Instance.objects.update(is_telemetry_enabled=False)
