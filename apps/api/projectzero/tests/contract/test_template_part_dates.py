# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Projects reject invalid cycle or module dates before creating anything. Lists omit those parts."""

import pytest

from projectzero.proj.template_models import TemplateRun
from projectzero.tests.contract.test_template_projects import office_move, row, run_of
from projectzero.tests.contract import test_templates_api
from plane.db.models import Project

team = test_templates_api.org

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("templates")]


@pytest.mark.parametrize(
    "change,at,code",
    [
        (lambda d: d["modules"][0].update(start="{{cycle1.end}}", due="START"), "module:1.start", "starts_after_due"),
        (lambda d: d["cycles"][0].update(end="START - 1"), "cycle:1.start", "starts_after_due"),
        (lambda d: d["cycles"][0].pop("end"), "cycle:1.end", "cycle_pair"),
        (lambda d: d["cycles"][0].pop("start"), "cycle:1.start", "cycle_pair"),
        (lambda d: d["modules"].append({"n": 5, "name": "Packing"}), "module:5.name", "duplicate_module"),
    ],
)
def test_project_preview_and_run_agree_before_writing(team, change, at, code):
    template = office_move(team, change=change)
    rows = [row(team)]
    body = {"target": {"folder": str(team.support.id)}, "rows": rows, "detail": 0}
    reply = team.call["Huda"]("POST", f"templates/{template['id']}/preview/", body)
    assert reply.status_code == 200
    plan = reply.json()["plan"]
    assert not plan["ok"]
    [problem] = plan["problems"]
    assert (problem["at"], problem["code"]) == (at, code)
    refused = run_of(team, template, rows)
    assert test_templates_api.refusal(refused) == (422, "rows_have_problems")
    assert refused.json()["details"]["rows"][0]["problems"] == [problem]
    assert not TemplateRun.objects.exists()
    assert not Project.objects.filter(identifier="MOVE").exists()
    made = run_of(team, template, rows, key="list", where={"department": str(team.it.id), "kind": "list"})
    assert made.json()["instances"][0]["state"] == "done"


def test_an_undated_cycle_and_a_module_with_just_a_due_date_remain_valid(team):
    def change(draft):
        draft["cycles"][0].update(start=None, end=None)
        draft["modules"][0]["due"] = "START + 5"

    template = office_move(team, change=change)
    made = run_of(team, template, [row(team)])
    assert made.json()["instances"][0]["state"] == "done"
