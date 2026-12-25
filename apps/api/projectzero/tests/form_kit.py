# SPDX-License-Identifier: AGPL-3.0-only

"""Forms for tests, made the way the editor makes them."""

import hashlib
import json

import pytest
from django.test import Client

from projectzero.forms import definition, forms, sharing
from projectzero.forms.form_models import Form
from projectzero.org import changes

ANSWERS = {"name": "Sara", "colour": "blue1", "rating": 4}


def item(id, type, title="A question", **values):
    if type in ("choice", "dropdown", "choices", "ranking"):
        values.setdefault("options", [{"id": f"{name}1", "label": name.title()} for name in ("blue", "green", "gold")])
    return {"id": id, "type": type, "title": title, **values}


ITEMS = [
    item("name", "short_text", "What is your name?", required=True),
    item("colour", "choice", "Which colour?", other=True),
    item("rating", "scale", "How was it?"),
]


def publish(owner, items=ITEMS, settings=None, answer=None, edit=None, read=None, **draft):
    """An open form. `answer`, `edit` and `read` are entries of an audience."""
    draft = {"title": "Team lunch", **draft, "items": items}
    with changes.automatic():
        form = forms.create(owner, definition.clean(draft))
        forms.change_settings(form, owner, settings or {}, answer)
        if edit or read:
            forms.share(form, owner, edit or [], read or [])
        forms.publish(form, owner)
    return Form.objects.get(id=form.id)


def settings(form, **given):
    form.settings = sharing.of(form) | given
    form.save()


def visitor(**headers):
    """Somebody who is not signed in: `visitor()("GET", f"f/{form.key}/")`"""
    client = Client()
    return lambda method, path, body=None: client.generic(
        method, f"/api/pz/{path}", "" if body is None else json.dumps(body), "application/json", headers=headers
    )


def solve(ask, form):
    """What the browser does before it sends."""
    asked = ask("GET", f"f/{form.key}/challenge/").json()
    for number in range(asked["most"] + 1):
        if hashlib.sha256(f"{asked['salt']}{number}".encode()).hexdigest() == asked["challenge"]:
            return {"salt": asked["salt"], "number": number, "signature": asked["signature"]}


def send(ask, form, values=ANSWERS, *, proof=False, method="POST", **more):
    now = sharing.of(Form.objects.get(id=form.id))
    keeps = "no_name" if proof else "name"
    if now["anonymous"]:
        keeps = "that_you_answered" if now["once"] else "nothing"
    body = {"version": 1, "values": values, "keeps": keeps, **more}
    if proof:
        body["proof"] = solve(ask, form)
    return ask(method, f"f/{form.key}/answers/", body)


@pytest.fixture(autouse=True)
def quick_proof(monkeypatch):
    monkeypatch.setattr("projectzero.forms.proof.MOST", 50)
