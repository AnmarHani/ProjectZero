# SPDX-License-Identifier: AGPL-3.0-only

"""The files that `manage.py pz_api_reference` writes and that the app gives out."""

from pathlib import Path
from typing import NamedTuple

FOLDER = Path(__file__).parent


class Kind(NamedTuple):
    # What the file is called when somebody downloads it.
    name: str
    content_type: str
    names: dict

    def path(self, locale):
        return FOLDER / self.names[locale]


KINDS = {
    # Its content type is its own, so nothing on the way out takes it for an answer about work.
    "openapi": Kind(
        "projectzero-openapi.json",
        "application/vnd.oai.openapi+json;version=3.1",
        {"en": "openapi.json", "ar": "openapi.json"},
    ),
    "text": Kind("projectzero-api.md", "text/markdown; charset=utf-8", {"en": "reference.md", "ar": "reference.ar.md"}),
}
