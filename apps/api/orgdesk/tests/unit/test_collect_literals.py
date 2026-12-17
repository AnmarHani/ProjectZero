# SPDX-License-Identifier: AGPL-3.0-only

import importlib.util
import os
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-07.6")]

REPO = Path(os.environ.get("ORGDESK_REPO") or Path(__file__).resolve().parents[5])


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("collect_literals", REPO / "scripts/orgdesk/collect_literals.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_text_has_an_arabic_one(script):
    assert script.problems(script.collect(), script.read("en"), script.read("ar")) == []


def test_finds_a_new_text_in_the_code(script, tmp_path):
    page = tmp_path / "apps/web/page.tsx"
    page.parent.mkdir(parents=True)
    page.write_text(
        """
        setToast({ type: TOAST.ERROR, title: t("toast.error"), message: err?.error ?? "Could not (really) save." });
        setToast({
          type: kind === "Not a text" ? "error" : "success",
          message: `${isEpic ? "Epic" : "Work item"} ${name} saved`,
        });
        const other = "Not in a pop-up";
        """
    )
    view = tmp_path / "apps/api/plane/app/view.py"
    view.parent.mkdir(parents=True)
    view.write_text('return Response({"error": f"No {thing} here"})\nraise ValidationError("Too long")\n')

    for path in (*script.CONSTANTS, script.MESSAGES):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).touch()

    found = script.collect(tmp_path) - script.BUILT
    assert found == {"Could not (really) save.", "Epic {1} saved", "Work item {1} saved", "No {1} here", "Too long"}
    assert script.problems({"Too long"}, {}, {}) == ["not in literals/en.json: Too long"]
    assert script.problems({"Too long"}, {"Too long": "Too long"}, {}) == ["no Arabic in literals/ar.json: Too long"]
