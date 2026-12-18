# SPDX-License-Identifier: AGPL-3.0-only

"""Every acceptance criterion of access, approvals, the queue and stand-ins has a test (design 10, NFR-12).

The criteria are read from `docs/specs/`, and the tests that prove them from the marker `fr("FR-12.7")` in the test
files. A criterion that nothing is built for yet is listed in PENDING with the milestone that builds it, so the list
says what is missing and gets shorter: a criterion that gains a test must leave it.
"""

import ast
import os
import re
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.fr("NFR-12")]

# The test container holds only apps/api, so deployments/orgdesk/test-api.sh mounts the repository and names it here.
REPO = Path(os.environ.get("ORGDESK_REPO") or Path(__file__).resolve().parents[5])
TESTS = Path(__file__).resolve().parents[1]

SPECS = ("FR-04", "FR-12", "FR-13", "FR-16")

# Criterion -> what builds it (design 13). Empty once all are built.
PENDING = {
    "FR-04.15": "Structure, TK-410 on: a role holds in every place inside its place",
    "FR-04.16": "Structure, TK-410 on: the department's default grant of Reader",
    "FR-04.17": "Structure, TK-410 on: the window People and roles",
    "FR-04.18": "Structure, TK-410 on: roles that cannot be given on the organization",
    "FR-04.19": "Structure, TK-410 on: Approver only through a step",
    "FR-04.20": "Structure, TK-410 on: the creator of a project or a list is its Manager",
    "FR-04.21": "Structure, TK-410 on: a Reader may comment and change nothing else",
    "FR-04.22": "Structure, TK-410 on: the comparison before and after the change of rules",
    "FR-12.9": "M3: conditions on chains and steps",
    "FR-12.14": "M3: the alternative of a step",
    "FR-12.15": "M3: the time target of a step",
    "FR-12.16": "M3: handing a late step over",
    "FR-12.17": "M3: no step is decided by time",
    "FR-13.5": "M3: working statuses of a department",
    "FR-13.8": "M3: links from a request to tasks",
    "FR-13.9": "M3: the Requests page of a department",
    "FR-13.10": "M3: To resolve across departments",
    "FR-16.1": "M3: leave and stand-in in the profile",
    "FR-16.2": "M3: a stand-in is asked as well",
    "FR-16.3": "M3: the first decision counts",
    "FR-16.4": "M3: Sara for Omar in the record",
    "FR-16.5": "M3: a stand-in sees only what they decide",
}

CRITERION = re.compile(r"^- \*\*(FR-\d+\.\d+[a-z]?)\*\*", re.MULTILINE)


def criteria(specs=REPO / "docs/specs", names=SPECS):
    """The criteria of these requirements, in the order of their files."""
    found = []
    for name in names:
        [path] = specs.glob(f"{name}-*.md")
        found += CRITERION.findall(path.read_text())
    return found


def markers(source):
    """What `fr(...)` names in one file, also as `pytest.mark.fr(...)` and in a `pytestmark` list."""
    named = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if name == "fr":
            named |= {arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)}
    return named


def tested(root=TESTS):
    """Every criterion that a test file names. This file names none, so it does not count itself."""
    return set().union(*(markers(path.read_text()) for path in root.rglob("test_*.py")))


def missing(all_criteria, proven, pending):
    """What the criteria lack, as sentences. Nothing when they are complete."""
    problems = [
        f"{id} has no test. Mark one with fr({id!r}), or list it in PENDING with what builds it"
        for id in all_criteria
        if id not in proven and id not in pending
    ]
    problems += [f"{id} has a test now: remove it from PENDING" for id in pending if id in proven]
    specs = ", ".join(SPECS)
    problems += [f"{id} is in PENDING but is no criterion of {specs}" for id in pending if id not in all_criteria]
    return problems


def test_every_criterion_has_a_test():
    found = criteria()
    assert len(found) > 40, "The specs were not found: set ORGDESK_REPO to the repository"
    assert missing(found, tested(), PENDING) == []
    print(f"{len(found) - len(PENDING)} of {len(found)} criteria have a test. Not built yet: {', '.join(PENDING)}")


def test_a_criterion_is_read_from_its_spec(tmp_path):
    (tmp_path / "FR-04-access.md").write_text(
        "# FR-04\n\n- **FR-04.1** Access.\n- **FR-04.2a** Roles.\n\n"
        "See **FR-04.9** in the text.\n  - **FR-04.3** nested\n"
    )
    assert criteria(tmp_path, ["FR-04"]) == ["FR-04.1", "FR-04.2a"]


def test_a_marker_counts_in_every_form():
    source = """
import pytest
from pytest import mark
pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-04.1")]
@pytest.mark.fr("FR-04.2")
def test_a(): ...
@mark.fr("FR-04.3")
@pytest.mark.parametrize("x", [pytest.param(1, marks=pytest.mark.fr("FR-04.4"))])
def test_b(x): ...
def test_c(): '''fr("FR-04.5") in a text is no marker'''
"""
    assert markers(source) == {"FR-04.1", "FR-04.2", "FR-04.3", "FR-04.4"}


def test_what_is_missing_is_said():
    assert missing(["FR-04.1", "FR-04.2", "FR-04.3"], {"FR-04.1", "FR-04.3"}, {"FR-04.3": "M2", "FR-04.9": "M3"}) == [
        "FR-04.2 has no test. Mark one with fr('FR-04.2'), or list it in PENDING with what builds it",
        "FR-04.3 has a test now: remove it from PENDING",
        "FR-04.9 is in PENDING but is no criterion of FR-04, FR-12, FR-13, FR-16",
    ]
