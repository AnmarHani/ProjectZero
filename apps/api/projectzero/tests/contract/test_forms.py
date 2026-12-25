# SPDX-License-Identifier: AGPL-3.0-only

"""Making a form, and who may do what with it."""

import json
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from projectzero.ai import limits
from projectzero.ai.connection_models import AICapabilityAssignment, AIConnection
from projectzero.core import notify
from projectzero.core.audit_models import AuditEntry
from projectzero.forms.form_models import Form
from projectzero.org.models import Team, TeamMember
from projectzero.org import changes
from projectzero.tests.desk import caller, person, refusal
from projectzero.tests.form_kit import ITEMS, item, publish, quick_proof, send, settings, visitor  # noqa: F401
from projectzero.tests.give import EVERYONE, ORG, give
from plane.db.models import FileAsset, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("forms")]

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def omar(workspace, make_user):
    return make_user("omar@example.com", display_name="Omar")


@pytest.fixture
def lina(workspace, make_user):
    return make_user("lina@example.com", display_name="Lina")


@pytest.fixture
def ask(sara):
    return caller(sara)


def upload(user, path, content=PNG, name="a.png", type="image/png", **values):
    client = Client()
    if user:
        client.force_login(user)
    return client.post(f"/api/pz/{path}", {"file": SimpleUploadedFile(name, content, type), **values})


def test_from_nothing_to_a_published_form(ask):
    made = ask("POST", "forms/", {})
    assert made.status_code == 201
    form = made.json()
    path = f"forms/{form['id']}/"
    assert (form["state"], form["draft"]["items"], form["is_mine"]) == ("draft", [], True)

    draft = {"title": "Lunch", "items": ITEMS}
    saved = ask("PATCH", path, {"draft": draft, "revision": form["revision"]})
    assert saved.json()["revision"] == 2
    published = ask("POST", f"{path}publish/").json()
    assert (published["state"], published["version"], published["is_changed"]) == ("open", 1, False)
    assert published["address"].endswith(f"/f/{Form.objects.get().key}/")

    listed = ask("GET", "forms/").json()["results"]
    assert [(row["name"], row["state"], row["answers"]) for row in listed] == [("Lunch", "open", 0)]
    assert [line["type"] for line in listed[0]["drawing"]] == ["short_text", "choice", "scale"]


def test_a_window_that_saves_late_does_not_undo_what_another_saved(ask, sara):
    path = f"forms/{publish(sara).id}/"
    first = ask("GET", path).json()
    assert ask("PATCH", path, {"draft": {"title": "One"}, "revision": first["revision"]}).status_code == 200
    late = ask("PATCH", path, {"draft": {"title": "Two"}, "revision": first["revision"]})
    assert refusal(late) == (409, "changed_elsewhere")
    assert ask("GET", path).json()["draft"]["title"] == "One"


def test_a_change_reaches_people_only_when_it_is_published(ask, sara):
    form = publish(sara)
    path = f"forms/{form.id}/"
    now = ask("GET", path).json()
    ask("PATCH", path, {"draft": now["draft"] | {"title": "Dinner"}, "revision": now["revision"]})
    assert ask("GET", path).json()["is_changed"] is True
    assert ask("GET", f"f/{form.key}/").json()["form"]["title"] == "Team lunch"
    assert ask("POST", f"{path}publish/").json()["version"] == 2
    assert ask("GET", f"f/{form.key}/").json()["form"]["title"] == "Dinner"


def test_an_unfinished_form_says_what_is_missing(ask):
    path = f"forms/{ask('POST', 'forms/', {}).json()['id']}/"
    draft = {"title": "Lunch", "items": [item("food", "choice", "", options=[])]}
    ask("PATCH", path, {"draft": draft, "revision": 1})
    refused = ask("POST", f"{path}publish/")
    assert refusal(refused) == (422, "not_ready")
    codes = [(one["item"], one["code"]) for one in refused.json()["details"]["problems"]]
    assert codes == [("food", "no_question"), ("food", "few_options")]
    assert Form.objects.get().live is None


def test_wrong_drafts_and_settings_are_refused(ask, sara):
    path = f"forms/{publish(sara).id}/"
    for body in (
        {"draft": {"title": 7}, "revision": 1},
        {"settings": {"who": "nobody"}},
        {"settings": {"most": 0}},
        {"settings": {"opens_at": "2027-01-02T10:00:00Z", "closes_at": "2027-01-01T10:00:00Z"}},
        {"settings": {"who": "chosen"}},
        {"audience": [{"kind": "person", "id": str(uuid4())}]},
        {"sharing": {"edit": []}},
        {"owner": "somebody"},
    ):
        assert ask("PATCH", path, body).status_code == 422, body
    assert ask("PATCH", path, {"draft": {"title": "x"}}).status_code == 409


def test_a_picture_of_another_form_cannot_be_used(ask, sara, omar):
    of_another = upload(omar, f"forms/{publish(omar).id}/pictures/").json()["id"]
    path = f"forms/{publish(sara).id}/"
    draft = {"title": "x", "items": [item("part", "section", picture=of_another)]}
    assert ask("PATCH", path, {"draft": draft, "revision": 1}).status_code == 422
    mine = upload(sara, f"{path}pictures/")
    assert mine.status_code == 201
    draft["items"][0]["picture"] = mine.json()["id"]
    assert ask("PATCH", path, {"draft": draft, "revision": 1}).status_code == 200


def test_pictures(ask, sara):
    form = publish(sara)
    path = f"forms/{form.id}/"
    assert refusal(upload(sara, f"{path}pictures/", b"<svg onload='x'/>", type="image/png")) == (
        422,
        "picture_wrong_type",
    )
    picture = upload(sara, f"{path}pictures/").json()["id"]
    shown = ask("GET", f"{path}pictures/{picture}/")
    assert (shown.content, shown["Content-Type"], shown["X-Content-Type-Options"]) == (PNG, "image/png", "nosniff")
    # Not published yet, so nobody else may have it.
    assert ask("GET", f"f/{form.key}/pictures/{picture}/").status_code == 404
    draft = {"title": "x", "items": [item("part", "section", picture=picture), *ITEMS]}
    ask("PATCH", path, {"draft": draft, "revision": 1})
    ask("POST", f"{path}publish/")
    assert ask("GET", f"f/{form.key}/pictures/{picture}/").content == PNG

    copy = ask("POST", f"{path}copy/").json()
    of_copy = copy["draft"]["items"][0]["picture"]
    assert of_copy != picture
    assert ask("DELETE", path).status_code == 204
    assert ask("GET", f"forms/{copy['id']}/pictures/{of_copy}/").content == PNG
    assert FileAsset.objects.filter(entity_type="PZ_FORM").count() == 1


def test_a_copy_has_the_questions_and_nothing_else(ask, sara, omar):
    form = publish(sara, settings={"who": "chosen", "most": 5}, answer=[person(omar)])
    send(caller(omar), form)
    copy = ask("POST", f"forms/{form.id}/copy/").json()
    assert (copy["name"], copy["answers"], copy["state"]) == ("Copy of Team lunch", 0, "draft")
    assert (copy["settings"]["who"], copy["settings"]["most"], copy["lists"]["answer"]) == ("signed_in", 5, [])
    assert copy["address"] != ask("GET", f"forms/{form.id}/").json()["address"]


def test_examples(ask, omar):
    listed = ask("GET", "forms/examples/").json()
    assert len(listed["results"]) == 8 and listed["can_describe"] is False
    for example in listed["results"]:
        made = ask("POST", "forms/", {"example": example["key"]})
        assert made.status_code == 201
        if made.json()["settings"]["who"] == "chosen":
            assert refusal(ask("POST", f"forms/{made.json()['id']}/publish/"))[1] == "not_ready"
            continue
        assert ask("POST", f"forms/{made.json()['id']}/publish/").status_code == 200, example["key"]
    assert ask("POST", "forms/", {"example": "unknown"}).status_code == 422


@pytest.mark.parametrize("role", ["stranger", "reader", "editor"])
def test_what_each_person_may_do(sara, omar, role):
    lists = {"stranger": {}, "reader": {"read": [person(omar)]}, "editor": {"edit": [person(omar)]}}[role]
    form = publish(sara, **lists)
    for _ in range(5):
        send(caller(sara), form)
    answer = str(form.answers.first().id)
    ask, path = caller(omar), f"forms/{form.id}/"
    reads = [
        ("GET", path, None),
        ("GET", f"{path}summary/", None),
        ("GET", f"{path}count/", None),
        ("GET", f"{path}answers/", None),
        ("GET", f"{path}answers/{answer}/", None),
        ("POST", f"{path}answers/export/", {"format": "csv"}),
    ]
    writes = [
        ("PATCH", path, {"draft": {"title": "x"}, "revision": 1}),
        ("PATCH", path, {"settings": {"most": 9}}),
        ("PATCH", path, {"is_open": False}),
        ("POST", f"{path}publish/", None),
        ("POST", f"{path}remind/", None),
        ("DELETE", f"{path}answers/{answer}/", None),
    ]
    for_owner = [("PATCH", path, {"sharing": {"edit": [], "read": []}}), ("DELETE", path, None)]
    for call in reads:
        assert ask(*call).status_code == (404 if role == "stranger" else 200), call
    for call in writes:
        refused = {"stranger": 404, "reader": 403}.get(role)
        assert (ask(*call).status_code == refused) == (refused is not None), call
    for call in for_owner:
        assert ask(*call).status_code == (404 if role == "stranger" else 403), call
    # What a stranger gets is what somebody gets who asks for a form that never was.
    if role == "stranger":
        unknown = ask("GET", f"forms/{uuid4()}/")
        assert unknown.content == ask("GET", path).content
        assert ask("GET", "forms/").json() == {"results": [], "without_owner": []}


def test_a_reader_is_not_told_who_else_works_on_it(sara, omar, lina):
    form = publish(sara, read=[person(omar)], edit=[person(lina)])
    assert caller(omar)("GET", f"forms/{form.id}/").json()["lists"] == {"edit": [], "read": [], "answer": []}
    lists = caller(lina)("GET", f"forms/{form.id}/").json()["lists"]
    assert [entry["label"] for entry in lists["read"]] == ["Omar"]


def test_admins_see_a_form_only_when_its_owner_is_gone(sara, omar):
    give(omar, "admin", ORG)
    form, ask = publish(sara), caller(omar)
    path = f"forms/{form.id}/"
    assert ask("GET", path).status_code == 404
    assert ask("PATCH", path, {"owner": "me", "reason": "x"}).status_code == 404
    assert ask("GET", "forms/").json() == {"results": [], "without_owner": []}

    sara.is_active = False
    sara.save()
    [left] = ask("GET", "forms/").json()["without_owner"]
    assert left.keys() == {"id", "name", "updated_at"}
    assert ask("GET", path).status_code == 404
    assert ask("PATCH", path, {"owner": "me"}).status_code == 422
    taken = ask("PATCH", path, {"owner": "me", "reason": "Sara left"})
    assert taken.json()["owner"]["display_name"] == "Omar"
    entry = AuditEntry.objects.get(action="form.taken_over")
    assert (entry.actor_id, entry.reason) == (omar.id, "Sara left")


def test_the_log_says_what_happened_to_a_form(ask, sara, omar):
    path = f"forms/{publish(sara).id}/"
    ask("PATCH", path, {"settings": {"anonymous": True, "closed_text": "Too late"}})
    ask("PATCH", path, {"sharing": {"edit": [person(omar)], "read": [EVERYONE]}})
    ask("PATCH", path, {"is_open": False})
    ask("DELETE", path)
    kept = dict(AuditEntry.objects.filter(target_type="form").values_list("action", "after"))
    assert set(kept) == {"form.published", "form.settings_changed", "form.shared", "form.closed", "form.deleted"}
    assert kept["form.settings_changed"] == {"anonymous": True}
    assert kept["form.shared"] == {"edits_form": [{"person": str(omar.id)}], "answers_of": [{"organization": True}]}
    assert not Form.objects.exists()


def test_public_forms_can_be_switched_off(sara, omar):
    give(omar, "admin", ORG)
    form = publish(sara, settings={"who": "anybody"})
    assert visitor()("GET", f"f/{form.key}/").status_code == 200
    assert caller(sara)("PUT", "settings/forms/", {"public_forms": False}).status_code == 403
    assert caller(omar)("PUT", "settings/forms/", {"public_forms": False}).json() == {"public_forms": False}
    assert visitor()("GET", f"f/{form.key}/").status_code == 404
    # People of the organization can still answer it.
    assert caller(sara)("GET", f"f/{form.key}/").status_code == 200
    other = publish(sara)
    refused = caller(sara)("PATCH", f"forms/{other.id}/", {"settings": {"who": "anybody"}})
    assert refusal(refused) == (409, "no_public_forms")
    assert AuditEntry.objects.filter(action="org.public_forms_switched").count() == 1


def test_a_setting_that_does_not_fit_the_published_form(ask, sara):
    path = f"forms/{publish(sara, [item('photo', 'file')]).id}/"
    refused = ask("PATCH", path, {"settings": {"who": "anybody"}})
    assert refusal(refused) == (409, "does_not_fit")
    assert refused.json()["details"]["problems"] == [{"item": "photo", "code": "needs_sign_in"}]


def test_settings_that_rule_each_other_out(ask, sara):
    path = f"forms/{publish(sara).id}/"
    now = ask("PATCH", path, {"settings": {"change": True, "copy": True, "notify": "each"}}).json()["settings"]
    assert (now["once"], now["change"]) == (True, True)
    now = ask("PATCH", path, {"settings": {"anonymous": True}}).json()["settings"]
    assert (now["once"], now["change"], now["copy"], now["notify"]) == (True, False, False, "daily")
    now = ask("PATCH", path, {"settings": {"who": "anybody"}}).json()["settings"]
    assert now["once"] is False


def test_a_new_address_ends_the_old_one(ask, sara):
    form = publish(sara)
    ask("PATCH", f"forms/{form.id}/", {"new_address": True})
    assert ask("GET", f"f/{form.key}/").status_code == 404
    assert ask("GET", f"f/{Form.objects.get().key}/").status_code == 200


@pytest.fixture
def team(omar, lina):
    with changes.automatic():
        team = Team.objects.create(name_en="Sales")
        TeamMember.objects.bulk_create(TeamMember(team=team, user=user) for user in (omar, lina))
    return team


def notices(user):
    return list(Notification.objects.filter(receiver=user).order_by("created_at").values_list("title", flat=True))


def test_invitations_and_reminders(ask, sara, omar, lina, team):
    form = publish(sara)
    path = f"forms/{form.id}/"
    told = ask("POST", f"{path}invite/", {"to": [{"kind": "team", "id": str(team.id)}], "message": "Before Friday"})
    assert told.json() == {"told": 2}
    assert (len(notices(omar)), len(notices(lina)), len(notices(sara))) == (1, 1, 0)
    assert "Before Friday" in str(Notification.objects.filter(receiver=omar).values().get())
    assert ask("GET", path).json()["waiting"] == 2

    send(caller(omar), form)
    assert ask("POST", f"{path}remind/").json()["told"] == 1
    assert (len(notices(omar)), len(notices(lina))) == (1, 2)
    assert refusal(ask("POST", f"{path}remind/")) == (409, "reminded_today")


def unread(user):
    """When their inbox is read."""
    notify.settle(user.id)
    return len(Notification.objects.filter(receiver=user, read_at=None))


def test_an_invitation_stays_unread_until_it_is_answered_or_too_late(ask, sara, omar, lina, team):
    form = publish(sara)
    ask("POST", f"forms/{form.id}/invite/", {"to": [{"kind": "team", "id": str(team.id)}], "message": ""})
    assert (unread(omar), unread(lina)) == (1, 1)
    send(caller(omar), form)
    ask("POST", f"forms/{form.id}/remind/")
    assert (unread(omar), unread(lina)) == (0, 2)
    settings(form, closes_at="2026-01-01T10:00:00Z")
    assert unread(lina) == 0


@pytest.mark.parametrize("once", [True, False])
def test_nobody_can_be_reminded_of_an_anonymous_form(ask, sara, omar, once):
    """Nobody knows whether somebody answered one that takes several answers, so its invitation is read when opened."""
    form = publish(sara, settings={"anonymous": True, "once": once, "who": "chosen"}, answer=[person(omar)])
    assert ask("POST", f"forms/{form.id}/invite/", {}).json() == {"told": 1}
    assert ask("GET", f"forms/{form.id}/").json()["waiting"] == 0
    assert refusal(ask("POST", f"forms/{form.id}/remind/")) == (409, "anonymous")
    assert Notification.objects.get(receiver=omar).data["pz"].get("until_done") is (True if once else None)
    send(caller(omar), form)
    assert unread(omar) == (0 if once else 1)


def test_a_form_is_described(ask, fake_ai):
    assert ask("POST", "forms/", {"description": "A lunch survey"}).status_code == 404
    connection = AIConnection.objects.create(
        name="Writer",
        base_url=fake_ai.url,
        model="writer",
        last_test_report={"address": fake_ai.url, "model": "writer", "schema_ok": True},
    )
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)
    AICapabilityAssignment.objects.update_or_create(capability="text", defaults={"connection": connection})
    assert ask("GET", "forms/examples/").json()["can_describe"] is True
    fake_ai.says = json.dumps(
        {
            "title": "Lunch \u2014 what do you like?",
            "questions": [
                {"type": "choice", "title": "Which day?", "required": True, "options": ["Monday", "Tuesday", "Monday"]},
                {"type": "choice", "title": "No options", "options": []},
                {"type": "script", "title": "<script>"},
                {"type": "short_text", "title": 7},
                "text",
                {"type": "scale", "title": "How hungry?"},
            ],
        }
    )
    made = ask("POST", "forms/", {"description": "A lunch survey"})
    assert made.status_code == 201
    draft = made.json()["draft"]
    assert (made.json()["state"], draft["title"]) == ("draft", "Lunch, what do you like?")
    assert [question["title"] for question in draft["items"]] == ["Which day?", "How hungry?"]
    assert [option["label"] for option in draft["items"][0]["options"]] == ["Monday", "Tuesday"]
    sent = json.dumps(fake_ai.requests[-1], ensure_ascii=False, default=str)
    assert "A lunch survey" in sent and "sara" not in sent.lower()

    fake_ai.says = "No"
    assert ask("POST", "forms/", {"description": "Another"}).status_code == 502
    assert Form.objects.count() == 1
