# SPDX-License-Identifier: AGPL-3.0-only

"""What a serializer and an example cannot say, written by hand in both languages.

`guide/<language>.md` is the introduction for whoever builds a program: signing in, paging, refusals and how the usual
things are done. `guide/notes.json` has, for some addresses, what one has to know besides:

    {"POST projects/{project_id}/work-items": {"en": …, "ar": …}}
"""

import json
from functools import cache
from pathlib import Path

from projectzero.api.reference import tables

FOLDER = Path(__file__).with_name("guide")


@cache
def guide(locale):
    return tables.filled((FOLDER / f"{locale}.md").read_text(encoding="utf-8").strip())


@cache
def by_address():
    return json.loads((FOLDER / "notes.json").read_text(encoding="utf-8"))
