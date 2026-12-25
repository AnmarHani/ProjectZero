# SPDX-License-Identifier: AGPL-3.0-only

import importlib.util
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

# The test container holds only apps/api, so deployments/projectzero/test-api.sh mounts the repository, named here.
REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
HEADER = "| ID | File | Change | Requirement | Milestone | State |\n|---|---|---|---|---|---|\n"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("check_patches", REPO / "scripts/projectzero/check_patches.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check


def test_the_register_matches_the_code(check):
    assert check(REPO) == []


@pytest.mark.parametrize(
    ("state", "code", "problem"),
    [
        ("done", "a()  # PROJECTZERO-PATCH(P1)", None),
        ("partly", "# PROJECTZERO-PATCH(P1) begin\na()\n# PROJECTZERO-PATCH(P1) end", None),
        ("planned", "a()", None),
        (None, "a()  # PROJECTZERO-PATCH(P1)", "no row"),
        ("planned", "a()  # PROJECTZERO-PATCH(P1)", "says planned"),
        ("done", "a()", "no marker"),
        ("done", "# PROJECTZERO-PATCH(P1) begin\na()", "do not pair up"),
        ("done", "# PROJECTZERO-PATCH(P1) end\n# PROJECTZERO-PATCH(P1) begin", "do not pair up"),
    ],
)
def test_mismatches_are_named(check, tmp_path, state, code, problem):
    (tmp_path / "scripts/projectzero").mkdir(parents=True)
    row = f"| P1  | `plane/a.py`   | x | {state}   |\n" if state else ""
    other = "| P2 | `plane/b.py` | x | planned |\n"
    (tmp_path / "scripts/projectzero/PATCHES.md").write_text(HEADER + row + other)
    (tmp_path / "plane").mkdir()
    (tmp_path / "plane/a.py").write_text(code)
    found = check(tmp_path)
    if problem is None:
        assert found == []
    else:
        assert len(found) == 1
        assert found[0].startswith("P1 plane/a.py: ") and problem in found[0]
