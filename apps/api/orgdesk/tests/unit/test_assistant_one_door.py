# SPDX-License-Identifier: AGPL-3.0-only

"""The assistant reads content in one place, so that one place decides what a person sees through it."""

import ast
from pathlib import Path

import pytest

from orgdesk.ai import assistant

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-34.27")]

FOLDER = Path(assistant.__file__).parent
CONTENT = ("plane.db", "orgdesk.req", "orgdesk.items", "orgdesk.org.access")
# What `run` writes about a plan that was confirmed (`orgdesk.ai.run_models`), never a thing of the person.
OWN_RECORDS = ("Run.objects", "RunStep.objects")


def imported(source):
    """Every module and every name that is imported, also inside a function."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {each.name for each in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert not node.level, "a relative import hides where it leads"
            found |= {node.module, *(f"{node.module}.{each.name}" for each in node.names)}
    return found


def reads_content(source):
    return any(f"{name}.".startswith(f"{each}.") for name in imported(source) for each in CONTENT)


@pytest.mark.parametrize(
    "source",
    [
        "from plane.db.models import Issue",
        "import plane.db.models as m",
        "from plane import db",
        "from orgdesk.org import access, workspace",
        "from orgdesk.org.access.read import readable",
        "def f():\n    from orgdesk import items",
        "from orgdesk.req import service",
    ],
)
def test_every_way_to_import_is_noticed(source):
    assert reads_content(source)


def test_what_is_free():
    assert not reads_content("from orgdesk.org.workspace import the_workspace\nfrom orgdesk.ai import states")


def test_only_one_module_reads_content():
    found = {path.stem for path in FOLDER.rglob("*.py") if reads_content(path.read_text())}
    assert found == {"sight"}
    # Other ways to the same rows. The assistant's own record of a confirmed plan is not content.
    for path in FOLDER.rglob("*.py"):
        if path.stem != "sight":
            text = path.read_text()
            for own in OWN_RECORDS:
                text = text.replace(own, "")
            for way in ("get_model", "import_module", "__import__", "connection", ".objects"):
                assert way not in text, f"{path.name}: {way}"
