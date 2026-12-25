# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (imported pytest fixtures)

"""Accounts of programs: who sees to them, and that no list of people has one. What they may be given is in
`test_service_account_limits.py`, what they ask for in `test_service_account_requests.py`, and that nobody signs in as
one in `test_password_tries.py`."""

import json
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from django.utils import timezone

from projectzero.core import email_rules, jobs, zones
from projectzero.core.audit_models import AuditEntry
from projectzero.org import access, audience, changes, deactivation, people
from projectzero.org.models import AudienceEntry, Grant, ServiceAccount, Token
from projectzero.org.tokens import service as tokens
from projectzero.proj.time_models import TimeEntry
from projectzero.tests import service_accounts
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import EVERYONE, ORG, give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import program, with_secret
from plane.db.models import Issue, IssueAssignee, Module, ModuleMember, Notification, ProjectMember, User
from plane.utils.grouper import issue_group_values

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

ALL = "service-accounts/"
SLUG = "/api/workspaces/northwind/"


@pytest.fixture
def boss(office, make_user):
    """An org admin who edits in Website and has nothing to do with Finance."""
    user = make_user("nadia@office.example.com", display_name="Nadia")
    give(user, "admin", ORG)
    give(user, "editor", {"project": office.web.id})
    return user


@pytest.fixture
def shop(office, boss):
    """A service account that edits in Website."""
    account = service_accounts.make(boss)
    give(account, "editor", {"project": office.web.id})
    return account


def body(responsible, **changed):
    return {"name": "Shop", "purpose": "Orders from the shop", "responsible": str(responsible.id), **changed}


def new_token(**changed):
    return {"name": "Backend", "areas": {"work": "write"}, "places": None, "expires_at": None, **changed}


def secret_of(by, account, **changed):
    answer = caller(by)("POST", f"{ALL}{account.id}/tokens/", new_token(**changed))
    assert answer.status_code == 201, answer.content
    return answer.json()["secret"]


# The account itself


def test_an_admin_makes_changes_and_deletes_one(office, boss):
    call = caller(boss)
    answer = call("POST", ALL, body(office.sara))
    assert answer.status_code == 201, answer.content
    made = answer.json()
    assert made == {
        "id": made["id"],
        "name": "Shop",
        "purpose": "Orders from the shop",
        "picture": None,
        "responsible": {"id": str(office.sara.id), "display_name": "Sara", "is_active": True},
        "state": "active",
        "made_at": made["made_at"],
        "made_by": {"id": str(boss.id), "display_name": "Nadia", "is_active": True},
        "tokens": 0,
        "last_used_at": None,
        "access": [],
    }
    one = f"{ALL}{made['id']}/"
    changed = call("PATCH", one, {"name": "Web shop", "responsible": str(office.lina.id)}).json()
    assert (changed["name"], changed["responsible"]["display_name"]) == ("Web shop", "Lina")
    assert changed["purpose"] == made["purpose"]
    assert call("PATCH", one, {"purpose": "Returns"}).json()["purpose"] == "Returns"
    assert [each["name"] for each in call("GET", ALL).json()["results"]] == ["Web shop"]
    assert call("GET", f"{ALL}?search=nothing").json()["results"] == []
    assert call("POST", f"{one}pause/").json()["state"] == "paused"
    assert call("POST", f"{one}resume/").json()["state"] == "active"
    assert call("DELETE", one).status_code == 204
    assert call("GET", ALL).json()["results"] == []
    for method, path in (("GET", one), ("PATCH", one), ("DELETE", one), ("POST", f"{one}resume/")):
        assert refusal(call(method, path, {})) == (404, "not_found")

    log = AuditEntry.objects.filter(target_type="service_account").order_by("at", "id")
    assert [entry.action.partition(".")[2] for entry in log] == [
        "made",
        "changed",
        "changed",
        "paused",
        "resumed",
        "deleted",
    ]
    assert {entry.actor_id for entry in log} == {boss.id}
    assert log[1].after == {"name": "Web shop", "responsible_id": str(office.lina.id)}
    assert (log[2].before, log[2].after) == (None, {"name": "Web shop", "parts": ["purpose"]})
    told = str(list(log.values("before", "after")))
    assert "Orders" not in told and "Returns" not in told, "whoever reads the log may not know what it is for"


@pytest.mark.parametrize("wrong", [{"name": ""}, {"purpose": ""}, {"responsible": None}, {"name": "x" * 101}])
def test_it_needs_a_name_a_purpose_and_somebody_responsible(office, boss, shop, wrong):
    [field] = wrong
    for method, path in (("POST", ALL), ("PATCH", f"{ALL}{shop.id}/")):
        answer = caller(boss)(method, path, body(office.sara) | wrong)
        assert refusal(answer) == (422, "invalid") and list(answer.json()["details"]["fields"]) == [field]


def test_only_a_person_who_works_here_is_responsible(office, boss, shop):
    office.lina.is_active = False
    office.lina.save()
    for who in (office.lina, shop):
        answer = caller(boss)("POST", ALL, body(who))
        assert answer.json()["details"]["fields"] == {"responsible": ["does_not_exist"]}


def test_nobody_else_sees_to_them(office, boss, shop):
    one = f"{ALL}{shop.id}/"
    token = caller(boss)("POST", f"{one}tokens/", new_token()).json()["id"]
    addresses = [
        ("GET", ALL),
        ("POST", ALL),
        ("GET", one),
        ("PATCH", one),
        ("DELETE", one),
        ("POST", f"{one}pause/"),
        ("POST", f"{one}resume/"),
        ("PUT", f"{one}picture/"),
        ("DELETE", f"{one}picture/"),
        ("GET", f"{one}tokens/"),
        ("POST", f"{one}tokens/"),
        ("PATCH", f"{one}tokens/{token}/"),
        ("DELETE", f"{one}tokens/{token}/"),
        ("POST", f"{one}tokens/{token}/rotate/"),
    ]
    by_token = program(boss)
    for method, path in addresses:
        assert refusal(caller(office.sara)(method, path, {})) == (403, "forbidden"), path
        assert by_token(method, path, {}).status_code == 404, path


# No person


def test_no_list_of_people_has_one(office, boss, shop):
    """It works in the project like everybody else there, and nobody finds it among them."""
    assert ProjectMember.objects.filter(project=office.web, member=shop, is_active=True).exists()
    call = caller(boss)
    project = f"{SLUG}projects/{office.web.id}/"
    client = Client()
    client.force_login(boss)
    for path in (
        f"{SLUG}members/",
        f"{SLUG}members/?include_inactive=true",
        f"{project}members/",
        f"{project}members/?audiences=true",
        f"{SLUG}entity-search/?query_type=user_mention&query=Shop&count=20",
        f"{SLUG}entity-search/?query_type=user_mention&query=Shop&count=20&project_id={office.web.id}",
        "/api/pz/audience-options/?search=Shop",
        "/api/pz/workload/places/",
        "/api/pz/meetings/people/",
        f"{SLUG}projects/{office.web.id}/",
        f"{project}modules/",
    ):
        answer = client.get(path)
        assert answer.status_code == 200, (path, answer.content)
        if path.endswith("audiences=true"):
            rows, given = answer.json()["results"], answer.json()["audiences"]
            assert str(shop.id) not in json.dumps(rows, default=str)
            [row] = [row for row in given if row["audience"][0].get("service_account")]
            assert row["audience"][0]["label"] == "Shop", "whoever decides there sees that it has a role"
        else:
            assert str(shop.id) not in answer.content.decode(), path
    assert refusal(call("GET", f"people/{shop.id}/")) == (404, "not_found")
    assert client.get(f"{SLUG}user-profile/{shop.id}/").status_code == 404
    assert shop.id not in issue_group_values("assignees__id", "northwind", office.web.id)
    assert shop.id not in issue_group_values("assignees__id", "northwind", user=boss)


def test_it_is_not_everyone(office, boss, shop):
    everyone = audience.members(Grant.objects.get(id=give([EVERYONE], "reader", ORG).id).audience)
    assert shop.id not in everyone
    assert shop.id not in people.active().values_list("id", flat=True)
    assert shop.id not in access.holders("project.read", {"project": office.web.id})
    assert not access.can(shop.id, "project.read", {"project": office.finance.id})
    assert access.can(shop.id, "project.read", {"project": office.web.id})


def test_it_cannot_be_named_as_a_person(office, boss, shop):
    call, lina = caller(boss), office.lina
    team = call("POST", "teams/", {"name": {"en": "Design", "ar": ""}}).json()["id"]
    department = call("POST", "departments/", {"code": "IT", "name": {"en": "IT", "ar": ""}}).json()["id"]
    away = {"starts_on": "2030-01-01", "ends_on": "2030-01-02", "stand_in": str(shop.id)}
    tries = {
        "manager": call("PATCH", f"people/{lina.id}/", {"manager": str(shop.id)}),
        "person": call("POST", f"teams/{team}/members/", {"person": str(shop.id)}),
        "person ": call("POST", f"departments/{department}/members/", {"person": str(shop.id)}),
        "stand_in": caller(lina)("PUT", "me/leave/", away),
    }
    for field, answer in tries.items():
        assert answer.json()["details"]["fields"] == {field.strip(): ["does_not_exist"]}, field
    for method, path in (("POST", "deactivate/"), ("PATCH", ""), ("GET", "leave/")):
        assert refusal(call(method, f"people/{shop.id}/{path}", {})) == (404, "not_found"), path


def test_it_is_assigned_to_nothing(office, boss, shop):
    client = Client()
    client.force_login(boss)
    path = f"{SLUG}projects/{office.web.id}/issues/"
    both = {"name": "Flyer", "assignee_ids": [str(shop.id), str(office.lina.id)]}
    assert client.post(path, both, "application/json").status_code == 201
    assert list(IssueAssignee.objects.values_list("assignee", flat=True)) == [office.lina.id]


def test_it_is_in_no_module(office, boss, shop):
    client, path = Client(), f"{SLUG}projects/{office.web.id}/modules/"
    client.force_login(boss)
    for wrong in ({"lead_id": str(shop.id)}, {"member_ids": [str(shop.id), str(office.lina.id)]}):
        assert client.post(path, {"name": "Launch", **wrong}, "application/json").status_code == 400
    lina = {"name": "Launch", "lead_id": str(office.lina.id), "member_ids": [str(office.lina.id)]}
    made = client.post(path, lina, "application/json")
    assert made.status_code == 201, made.content
    one = f"{path}{made.json()['id']}/"
    assert client.patch(one, {"lead_id": str(shop.id)}, "application/json").status_code == 400
    assert Module.objects.get().lead == office.lina and ModuleMember.objects.get().member == office.lina


def test_it_logs_no_time(office, shop):
    """The reports by person would count a program."""
    office.web.is_time_tracking_enabled = True
    office.web.save()
    item = Issue.objects.create(project=office.web, name="Flyer")
    call, time = program(shop, {"time": "write", "work": "read"}), f"work-items/{item.id}/time/"
    entry = {"entry_date": str(zones.today(shop)), "minutes": 60}
    assert refusal(call("POST", time, entry)) == (403, "people_only")
    assert refusal(call("POST", f"{time}timer/", {})) == (403, "people_only")
    assert call("GET", time).json()["can_log"] is False
    assert not TimeEntry.objects.exists()
    assert caller(office.sara)("POST", f"items/{item.id}/time/", entry).status_code == 201


def test_its_time_zone_is_that_of_the_organization(shop):
    shop.user_timezone = "Asia/Tokyo"
    assert zones.of(shop) == zones.of(None)


# What it makes


def test_what_it_makes_carries_its_name(office, boss, shop):
    call = with_secret(secret_of(boss, shop))
    made = call("POST", f"projects/{office.web.id}/work-items/", {"name": "Order 17"})
    assert made.status_code == 201, made.content
    item = Issue.objects.get(name="Order 17")
    assert item.created_by == shop
    said = call("POST", f"projects/{office.web.id}/work-items/{item.id}/comments/", {"comment_html": "<p>Paid</p>"})
    assert said.status_code == 201, said.content
    names = [{"id": str(shop.id), "display_name": "Shop", "avatar_url": None}]
    for person in (office.sara, office.vera, boss):
        assert caller(person)("GET", f"{ALL}names/").json()["results"] == names
    assert call("GET", "service-accounts/names/").json()["results"] == names
    assert call("GET", "projects/").json()["results"][0]["id"] == str(office.web.id)

    assert caller(boss)("DELETE", f"{ALL}{shop.id}/").status_code == 204
    assert call("GET", "me/").status_code == 401
    shop.refresh_from_db()
    assert (shop.is_active, shop.display_name) == (False, "Shop")
    assert not Grant.objects.filter(audience__entries__user=shop, revoked_at=None).exists()
    assert not ProjectMember.objects.filter(member=shop, is_active=True).exists()
    assert caller(office.sara)("GET", f"{ALL}names/").json()["results"] == names, "what it made still names it"


def test_whoever_sees_nothing_of_it_does_not_learn_that_it_exists(office, boss, shop, make_user):
    other = service_accounts.make(boss, "Payroll")
    give(other, "editor", {"project": office.finance.id})
    nobody = make_user("new@office.example.com")
    seen = {
        user: [row["display_name"] for row in caller(user)("GET", f"{ALL}names/").json()["results"]]
        for user in (office.sara, office.vera, boss, nobody)
    }
    assert seen == {office.sara: ["Shop"], office.vera: ["Payroll", "Shop"], boss: ["Payroll", "Shop"], nobody: []}
    limited = program(office.vera, {"work": "read"}, [{"project": office.web.id}])
    assert [row["display_name"] for row in limited("GET", "service-accounts/names/").json()["results"]] == ["Shop"]


def test_it_gets_no_notice_and_no_email(office, boss, shop):
    choices = email_rules.item_choices(shop.id)
    assert not any(getattr(choices, field) for field in email_rules.ITEM_FIELDS.values())
    tokens.make(shop, name="x", areas={"work": "read"}, places=None, expires_at=None)
    assert not Notification.objects.filter(receiver=shop).exists()


# Its picture


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_its_picture(office, boss, shop):
    client = Client()
    client.force_login(boss)
    address = f"/api/pz/{ALL}{shop.id}/picture/"

    def put(data):
        form = encode_multipart(BOUNDARY, {"picture": SimpleUploadedFile("x.png", data)})
        return client.put(address, form, content_type=MULTIPART_CONTENT)

    shown = put(PNG)
    assert shown.status_code == 200, shown.content
    url = shown.json()["picture"]
    [name] = caller(office.sara)("GET", f"{ALL}names/").json()["results"]
    assert url and name["avatar_url"] == url
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><path d="M0 0h1v1z"/></svg>'
    assert refusal(put(svg)) == (422, "picture_wrong_type")
    assert refusal(put(b"text")) == (422, "logo_wrong_type")
    assert client.delete(address).json()["picture"] is None
    assert AuditEntry.objects.filter(action="service_account.changed", after__parts=["picture"]).count() == 2


# Its tokens


def test_an_admin_makes_rotates_and_revokes_its_tokens(office, boss, shop):
    call, address = caller(boss), f"{ALL}{shop.id}/tokens/"
    soon = timezone.now() + timedelta(days=5)
    answer = call("POST", address, new_token(expires_at=soon.isoformat()))
    made = answer.json()
    assert answer.status_code == 201 and answer["Cache-Control"] == "no-store"
    assert (made["person"]["display_name"], made["service_account"], made["state"]) == ("Shop", True, "live")
    first = with_secret(made["secret"])
    assert first("GET", "me/").json()["display_name"] == "Shop"
    [listed] = call("GET", address).json()["results"]
    assert listed == {key: value for key, value in made.items() if key != "secret"} | {
        "last_used_at": listed["last_used_at"]
    }

    one = f"{address}{made['id']}/"
    assert call("PATCH", one, {"areas": {"work": "read"}}).json()["areas"] == {"work": "read"}
    rotated = call("POST", f"{one}rotate/", {"old_secret_ends": "now", "expires_at": None})
    assert rotated.status_code == 200 and rotated["Cache-Control"] == "no-store"
    second = with_secret(rotated.json()["secret"])
    assert (first("GET", "me/").status_code, second("GET", "me/").status_code) == (401, 200)
    assert call("GET", f"{ALL}{shop.id}/").json()["tokens"] == 1
    assert call("DELETE", one).json() == {"goes_on": []}
    assert second("GET", "me/").status_code == 401
    assert refusal(call("DELETE", one)) == (404, "not_found")
    log = AuditEntry.objects.filter(target_type="token").order_by("at", "id")
    assert [entry.action for entry in log] == ["token.made", "token.changed", "token.rotated", "token.revoked"]
    assert {(entry.actor_id, entry.after and entry.after["person"]) for entry in log[:3]} == {(boss.id, str(shop.id))}


def test_a_token_is_found_with_its_own_account_only(office, boss, shop):
    other = service_accounts.make(boss, "Other")
    token = tokens.make(shop, name="x", areas={"work": "read"}, places=None, expires_at=None)[0]
    own = tokens.make(boss, name="x", areas={"work": "read"}, places=None, expires_at=None)[0]
    for account, id in ((other, token.id), (shop, own.id)):
        path = f"{ALL}{account.id}/tokens/{id}/"
        assert refusal(caller(boss)("DELETE", path)) == (404, "not_found")
        assert refusal(caller(boss)("PATCH", path, {"name": "y"})) == (404, "not_found")
    assert caller(boss)("GET", f"{ALL}{boss.id}/tokens/").status_code == 404, "a person is no service account"


def test_the_switch_is_about_people_and_the_longest_time_about_all(boss, shop):
    call = with_secret(secret_of(boss, shop))
    rules = {"personal_tokens": False, "longest_days": None, "confirm": True}
    assert caller(boss)("PUT", "settings/tokens/", rules).status_code == 200
    assert call("GET", "me/").status_code == 200
    secret_of(boss, shop, name="Another")
    rules |= {"longest_days": 30, "confirm": False}
    asked = caller(boss)("PUT", "settings/tokens/", rules)
    assert asked.json()["details"] == {"paused": 0, "shortened": 2, "ended": 0}
    assert caller(boss)("PUT", "settings/tokens/", rules | {"confirm": True}).status_code == 200
    assert all(token.expires_at for token in Token.objects.filter(account=shop))
    late = caller(boss)("POST", f"{ALL}{shop.id}/tokens/", new_token())
    assert refusal(late) == (422, "token_too_long")


def test_it_has_nothing_personal(boss, shop):
    answer = caller(boss)("POST", f"{ALL}{shop.id}/tokens/", new_token(areas={"personal": "read"}))
    assert refusal(answer) == (422, "service_account_not_personal")


def test_a_paused_one_does_nothing_until_it_goes_on(office, boss, shop):
    call, one = with_secret(secret_of(boss, shop)), f"{ALL}{shop.id}/"
    caller(boss)("POST", f"{one}pause/")
    assert call("GET", "me/").status_code == 401
    assert not ProjectMember.objects.filter(member=shop, is_active=True).exists()
    [token] = caller(boss)("GET", f"{one}tokens/").json()["results"]
    assert token["state"] == "paused"
    assert refusal(caller(boss)("POST", f"{one}tokens/", new_token())) == (409, "service_account_paused")
    caller(boss)("POST", f"{one}resume/")
    assert call("GET", "me/").status_code == 200
    assert call("GET", f"projects/{office.web.id}/work-items/").status_code == 200


# Who is responsible


def test_the_responsible_person_hears_of_a_new_token(office, boss):
    shop = service_accounts.make(office.sara, by=boss)
    secret_of(boss, shop)
    [notice] = Notification.objects.filter(receiver=office.sara)
    assert notice.data["pz"]["kind"] == "service_account.token_made"
    assert "Shop" in notice.title and not Notification.objects.filter(receiver=boss).exists()
    # The page of the account is closed to them.
    assert notice.data["pz"]["open"] is None


def test_they_hear_of_a_new_secret_and_of_more_rights(office, boss):
    shop = service_accounts.make(office.sara, by=boss)
    one = f"{ALL}{shop.id}/tokens/"
    token = caller(boss)("POST", one, new_token(areas={"work": "read"})).json()
    caller(boss)("PATCH", f"{one}{token['id']}/", {"name": "Another name"})
    caller(boss)("PATCH", f"{one}{token['id']}/", {"areas": {"work": "write"}})
    caller(boss)("POST", f"{one}{token['id']}/rotate/", {"old_secret_ends": "now", "expires_at": None})
    titles = list(
        Notification.objects.filter(receiver=office.sara).order_by("created_at").values_list("title", flat=True)
    )
    assert [("New access token" in t, "can do more" in t, "New secret" in t) for t in titles] == [
        (True, False, False),
        (False, True, False),
        (False, False, True),
    ]


def test_it_works_on_when_the_responsible_person_leaves(office, boss):
    shop = service_accounts.make(office.lina, by=boss)
    call = with_secret(secret_of(boss, shop))
    with changes.change(boss) as ch:
        deactivation.deactivate(ch, office.lina)
    jobs.run_due()
    assert call("GET", "me/").status_code == 200
    [notice] = Notification.objects.filter(data__pz__kind="service_account.without_responsible")
    assert notice.receiver == boss and "Shop" in notice.title
    assert notice.data["pz"]["open"] == {"type": "settings", "page": f"api/{shop.id}"}
    shown = caller(boss)("GET", f"{ALL}{shop.id}/").json()
    assert shown["responsible"] == {"id": str(office.lina.id), "display_name": "Lina", "is_active": False}
    assert ServiceAccount.objects.get().responsible == office.lina
    assert User.objects.get(id=shop.id).is_active and AudienceEntry.objects.filter(user=shop).count() == 0
