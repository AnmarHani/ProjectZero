# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from projectzero.api.reference import files, openapi, operations, promise, text


def made():
    """{path: what it holds when it is fresh}"""
    return {
        files.FOLDER / "openapi.json": openapi.text(),
        files.FOLDER / "reference.md": text.text("en"),
        files.FOLDER / "reference.ar.md": text.text("ar"),
    }


class Command(BaseCommand):
    help = "Write the reference of the addresses for programs anew: OpenAPI, and a text for AI agents."

    def add_arguments(self, parser):
        parser.add_argument(
            "--publish", action="store_true", help="With a release: promise everything that it says now."
        )

    def handle(self, **options):
        after = promise.now()
        if options["publish"]:
            promise.FILE.write_text(promise.text_of(after), encoding="utf-8")
        elif broken := list(promise.broken(promise.published(), after)):
            raise CommandError("Nothing was written. Published before, and gone or closed now:\n" + "\n".join(broken))
        for path, content in made().items():
            path.write_text(content, encoding="utf-8")
        self.stdout.write(f"{len(operations())} addresses and methods described.")
