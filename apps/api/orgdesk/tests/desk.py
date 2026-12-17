# SPDX-License-Identifier: AGPL-3.0-only

"""A department that people send requests to. Import the fixture where it is used."""

import json
from types import SimpleNamespace

import pytest
from django.test import Client

from orgdesk.org import changes, departments
from orgdesk.org.models import Person
from orgdesk.req import service, types
from orgdesk.req.models import Assignment, Request, RequestType
from orgdesk.tests.give import EVERYONE, give

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
NAME = {"en": "New laptop", "ar": "حاسوب جديد"}


def both(en, ar=""):
    return {"en": en, "ar": ar}


def question(type, label, options=(), **kw):
    return {
        "key": f"key of {type}",
        "field_id": None,
        "type": type,
        "label": label,
        "help": both(""),
        "required": False,
        "options": [{"key": f"key of {option['en']}", "id": None, "label": option} for option in options],
        **kw,
    }


QUESTIONS = [
    question("text", both("Model", "الطراز"), required=True, help=both("As on the list.", "كما في القائمة.")),
    question("long_text", both("Why do you need it?", "سبب الحاجة")),
    question("number", both("Price", "السعر")),
    question("date", both("Needed by", "مطلوب قبل")),
    question("dropdown", both("Screen", "الشاشة"), [both("13 inch", "13 بوصة"), both("15 inch", "15 بوصة")]),
    question("checkbox", both("My manager agrees", "بموافقة المدير"), required=True),
]


def draft(*questions, title=both("About the laptop", "عن الحاسوب")):
    return {
        "form": {"sections": [{"key": "s1", "title": title, "questions": list(questions)}]},
        "chain": {"steps": []},
    }


def person(user):
    return {"kind": "person", "id": str(user.id)}


REQUESTERS_MANAGER = {"kind": "role", "role": "requester_manager"}
DEPARTMENT_MANAGER = {"kind": "role", "role": "department_manager"}


def step(name, *approvers, rule="all"):
    return {"key": f"step {name}", "name": both(name), "rule": rule, "approvers": list(approvers)}


def with_steps(*steps):
    """The usual form with approval steps."""
    return draft(*QUESTIONS) | {"chain": {"steps": list(steps)}}


def publish(manager, department, name=NAME, form=None, requesters=(EVERYONE,), resolvers=(), viewers=(), **switches):
    with changes.change(manager, "test") as ch:
        type = types.create(ch, department, name, ICON)
        types.save_draft(ch, type, form or draft(*QUESTIONS))
        types.set_people(ch, type, list(requesters), list(resolvers), list(viewers))
        types.update(ch, type, **switches)
        types.publish(ch, type)
    return RequestType.objects.get(id=type.id)


@pytest.fixture
def desk(workspace, make_user):
    """Mona manages IT and Omar resolves its requests. Everyone may ask for a laptop, and Sara does."""
    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    it.refresh_from_db()
    mona, omar, sara = (
        make_user(f"{name.lower()}@example.com", display_name=name) for name in ("Mona", "Omar", "Sara")
    )
    give(mona, "department_manager", {"department": it.id})
    give(omar, "resolver", {"department": it.id})
    laptop = publish(mona, it, resolvers=[person(omar)])
    return SimpleNamespace(it=it, mona=mona, omar=omar, sara=sara, laptop=laptop)


@pytest.fixture
def staff(desk, make_user):
    """Those whom steps name. Lina manages Sara."""
    found = {name: make_user(f"{name.lower()}@example.com", display_name=name) for name in ("Lina", "Huda", "Adam")}
    with changes.automatic():
        Person.objects.filter(user=desk.sara).update(manager=found["Lina"])
    return found


def field_ids(type):
    """{type of question: ID of its field} in the published form."""
    return {each["type"]: each["field_id"] for each in types.questions_of(types.definition(type))}


def answers(type, **given):
    """Enough to send it: `answers(laptop, number="1850")`."""
    ids = field_ids(type)
    return {ids[name]: value for name, value in ({"text": "T14", "checkbox": True} | given).items()}


def write(user, type, title="For the new colleague", **given):
    """A draft."""
    return service.create_draft(user, type.id, title, answers(type, **given))


def send(user, type, title="For the new colleague", **given):
    return service.submit(user, write(user, type, title, **given).pk)


def ask_approval(desk, *steps):
    """A request of Sara, under a type of its own that has these steps."""
    return send(desk.sara, publish(desk.mona, desk.it, form=with_steps(*steps), resolvers=[person(desk.omar)]))


def asked(user, request, number=1):
    """What asks the person at this step, or will, since the request was last sent."""
    round = again(request).cycle
    return Assignment.objects.system("test").get(request=request, approver=user, step__number=number, step__cycle=round)


def again(request):
    """The request as it is saved now."""
    return Request.objects.system("test").get(pk=request.pk)


def as_if(request, **columns):
    """The request with other values in its row, for what no command leads to yet."""
    Request.objects.system("test").filter(pk=request.pk).update(**columns)
    return again(request)


def caller(user):
    """`caller(sara)("GET", "me/requests/")`"""
    client = Client()
    client.force_login(user)
    return lambda method, path, body=None, **headers: client.generic(
        method, f"/api/od/{path}", "" if body is None else json.dumps(body), "application/json", headers=headers
    )


def refusal(response):
    return response.status_code, response.json()["code"]
