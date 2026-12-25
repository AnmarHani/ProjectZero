# SPDX-License-Identifier: AGPL-3.0-only

"""A project in which Sara works with others, for tests of the assistant. Import the fixtures where they are used."""

import json
from types import SimpleNamespace

import pytest

from projectzero.ai import limits
from projectzero.core.models import OrgSettings
from projectzero.items.personal_models import PersonalTask
from projectzero.tests.ai import call, put
from projectzero.tests.give import give
from plane.db.models import Project, State, Sticky

URL = "/api/pz/ai/assistant/ask"
# The first one on top of the page, as the owner's example has them.
NOTES = (
    "Call the print shop about the late boxes",
    "Banner sizes for the fair - ask Lina",
    "Book the van for Thursday",
    "Send the price list to Omar",
    "Renew the domain",
)
STATES = {
    "Backlog": "backlog",
    "Todo": "unstarted",
    "In Progress": "started",
    "Done": "completed",
    "Cancelled": "cancelled",
}


def make_project(workspace, name, code):
    """With Plane's five states in `.states`, by group. New items begin in Todo."""
    made = Project.objects.create(name=name, identifier=code, workspace=workspace, network=0)
    made.states = {
        group: State.objects.create(
            name=state, group=group, project=made, color="#000", sequence=number, default=group == "unstarted"
        )
        for number, (state, group) in enumerate(STATES.items())
    }
    return made


def stick(user, workspace, *texts):
    """Stickies, the first text on top of the page. A new sticky goes to the top."""
    made = [
        Sticky.objects.create(workspace=workspace, owner=user, description_html=f"<p>{text}</p>")
        for text in reversed(texts)
    ]
    return made[::-1]


def task(user, title, **columns):
    made = PersonalTask(owner=user, title=title, **columns)
    made.save()
    return made


@pytest.fixture(autouse=True)
def _empty_line(monkeypatch):
    monkeypatch.setattr(limits, "ASK_AGAIN_SECONDS", 0.05)
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)


@pytest.fixture
def office(workspace, make_user):
    """Sara, Lina and Adam work in Website, and Vera reads it. Finance is closed to Sara, and Vera works there."""
    web, finance = make_project(workspace, "Website relaunch", "WEB"), make_project(workspace, "Finance", "FIN")
    sara, lina, adam, vera = (
        make_user(f"{name.lower()}@office.example.com", display_name=name, first_name=name, last_name="Mansour")
        for name in ("Sara", "Lina", "Adam", "Vera")
    )
    for person in (sara, lina, adam):
        give(person, "editor", {"project": web.id})
    give(vera, "reader", {"project": web.id})
    give(vera, "editor", {"project": finance.id})
    stick(vera, workspace, "MARKER of Vera")
    task(vera, "MARKER of Vera")
    OrgSettings.get()
    return SimpleNamespace(workspace=workspace, web=web, finance=finance, sara=sara, lina=lina, adam=adam, vera=vera)


@pytest.fixture
def ask(fake_ai, office):
    """`ask("Turn my stickies into tasks", project=web, says=[step, …])`: the events of Sara's call."""

    def run(text, *, user=None, project=None, says=None, model="plan", schema_ok=True, when=lambda event: None, **more):
        fake_ai.says = says if says is None or isinstance(says, str) else json.dumps({"steps": says})
        report = {"address": fake_ai.url, "model": model, "schema_ok": schema_ok}
        settings = {"LLM_ENABLED": "1", "LLM_PER_PERSON_HOURLY": "100", **more}
        put(LLM_BASE_URL=fake_ai.url, LLM_MODEL=model, LLM_LAST_TEST=json.dumps(report), **settings)
        id = getattr(project, "id", project)
        body = {"text": text, "where": {"project": id and str(id)}}
        response, events = call(user or office.sara, URL, body, when=when)
        return response if events is None else events

    return run


def of(name, events):
    """The data of every event of that name."""
    return [data for each, data in events if each == name]


def told(fake_ai):
    """The instruction and the text of the last call."""
    [system, user] = fake_ai.requests[-1]["messages"]
    assert (system["role"], user["role"]) == ("system", "user")
    return system["content"], user["content"]


def marks(step):
    return {(mark["field"], mark["code"], mark["word"]) for mark in step["marks"]}
