# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand

from projectzero.org import setup
from plane.utils.host import base_host

LINE = "=" * 72


class Command(BaseCommand):
    help = (
        "Print a new setup code for a server that has no people yet. The code before it ends, and so does a lock "
        "after too many wrong codes."
    )

    def add_arguments(self, parser):
        parser.add_argument("--at-start", action="store_true", help="say nothing if the server is set up already")

    def handle(self, *, at_start, **options):
        code = setup.new_code()
        if code is None:
            if not at_start:
                self.stdout.write("This server is set up already, so there is no setup code.")
            return
        self.stdout.write(
            f"\n{LINE}\n\n"
            f"  This server is new. Open this address to set it up:\n\n      {base_host(None, is_app=True)}\n\n"
            f"  and enter this setup code:\n\n      {code}\n\n"
            "  It works once. For a new code, run this in the api container:\n\n"
            "      python manage.py pz_setup_code\n\n"
            f"{LINE}\n"
        )
