# SPDX-License-Identifier: AGPL-3.0-only

"""Making, changing, rotating and revoking access tokens, and what the organization allows. What a program can do with
one is in `test_token_calls.py`."""

import json
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.org import changes, deactivation, departments
from projectzero.org.models import Token, TokenSecret
from projectzero.org.tokens import areas, secret, service
from projectzero.tests.desk import caller
from projectzero.tests.give import ORG, give
from plane.db.models import Notification, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

MINE = "me/tokens/"
SETTINGS = "settings/tokens/"


def in_days(days):
    return (timezone.now() + timedelta(days=days)).isoformat()


def body(**changed):
    return {"name": "Reports", "areas": {"work": "read"}, "places": None, "expires_at": in_days(30)} | changed


def rules(on=True, days=None, **more):
    return {"personal_tokens": on, "longest_days": days, "agent_sign_in": True, **more}


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def huda(workspace, make_user):
    """An org admin."""
    user = make_user("huda@example.com", display_name="Huda")
    give(user, "admin", ORG)
    return user


@pytest.fixture
def web(workspace, huda):
    return Project.objects.create(name="Website", identifier="WEB", network=0, workspace=workspace)


def make(user, **changed):
    answer = caller(user)("POST", MINE, body(**changed))
    assert answer.status_code == 201, answer.content
    return answer.json()


@pytest.mark.feature("audit")
def test_the_secret_is_in_the_answer_that_makes_it_and_nowhere_else(sara, caplog):
    call = caller(sara)
    answer = call("POST", MINE, body())
    made = answer.json()
    text = made["secret"]
    assert secret.is_well_formed(text) and answer["Cache-Control"] == "no-store"
    assert (made["name"], made["areas"], made["places"], made["state"]) == ("Reports", {"work": "read"}, None, "live")
    [kept] = TokenSecret.objects.all()
    assert (kept.digest, kept.last_four) == (secret.digest(text), text[-4:])

    listed = call("GET", MINE)
    [shown] = listed.json()["results"]
    assert shown == {key: value for key, value in made.items() if key != "secret"}
    assert [each["last_four"] for each in shown["secrets"]] == [text[-4:]]
    [entry] = AuditEntry.objects.filter(action="token.made")
    assert entry.after["areas"] == ["work.read"] and entry.target_id == made["id"]
    everywhere = [listed.content.decode(), caplog.text, json.dumps(entry.after), entry.reason]
    everywhere += [json.dumps(row.data) for row in Notification.objects.all()]
    assert not any(text in place for place in everywhere)
    assert not any(text in str(value) for row in Token.objects.values() for value in row.values())


def test_a_mistyped_secret_is_known_without_the_database(django_assert_num_queries):
    text = secret.new()
    other = "A" if text[10] != "A" else "B"
    with django_assert_num_queries(0):
        assert secret.is_well_formed(text)
        for wrong in ("", "pz_", text[:-1], text + "a", text[:10] + other + text[11:], text + "\n", "Pz_" + text[3:]):
            assert not secret.is_well_formed(wrong)


def test_the_person_is_told(sara):
    make(sara)
    [notice] = Notification.objects.filter(receiver=sara)
    assert notice.data["pz"]["kind"] == "token.made" and "Reports" in notice.title
    assert notice.data["pz"]["open"] == {"type": "settings", "page": "api-tokens"}
    groups = caller(sara)("GET", "me/notification-preferences/").json()
    assert "token.made" in json.dumps(groups)


def test_the_person_is_told_of_whatever_adds_to_it(sara, web):
    give(sara, "reader", {"project": web.id})
    call, place = caller(sara), [{"project": str(web.id)}]
    made = make(sara, areas={"work": "read", "docs": "write"}, places=place)
    address = f"{MINE}{made['id']}/"

    def told(method, path, body):
        Notification.objects.all().delete()
        assert call(method, path, body).status_code == 200
        return [(row.data["pz"]["kind"], row.title.split(":")[0]) for row in Notification.objects.filter(receiver=sara)]

    more = [("token.made", "Your access token can do more")]
    for less in (
        {"name": "Reports"},
        {"areas": {"work": "read", "docs": "read"}},
        {"areas": {"work": "read"}, "places": place},
    ):
        assert told("PATCH", address, less) == []
    for wider in ({"areas": {"work": "write"}}, {"areas": {"work": "write", "time": "read"}}, {"places": None}):
        assert told("PATCH", address, wider) == more
    # From everything to one project is less, and back with another one is more.
    assert told("PATCH", address, {"places": place}) == []
    with changes.change(web.workspace.owner, "test") as ch:
        sales = departments.create(ch, code="SA", name_en="Sales")
        departments.join(ch, sales, sara)
    assert told("PATCH", address, {"places": [*place, {"department": str(sales.id)}]}) == more
    rotated = told("POST", f"{address}rotate/", {"old_secret_ends": "now", "expires_at": in_days(5)})
    assert rotated == [("token.made", "New secret for your access token")]


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": ""},
        {"name": "x" * 101},
        {"areas": {}},
        {"areas": {"everything": "read"}},
        {"areas": {"work": "manage"}},
        {"areas": {"audit": "write"}},
        {"places": []},
        {"places": [{"organization": True}]},
        {"places": [{"project": "1"}]},
        {"expires_at": "2020-01-01T00:00:00Z"},
    ],
)
def test_what_cannot_be_a_token_is_refused(sara, wrong):
    assert caller(sara)("POST", MINE, body(**wrong)).status_code == 422
    assert not Token.objects.exists()


@pytest.mark.parametrize("left_out", ["areas", "places", "expires_at"])
def test_nothing_is_given_by_leaving_something_out(sara, left_out):
    asked = {key: value for key, value in body().items() if key != left_out}
    assert caller(sara)("POST", MINE, asked).status_code == 422


def test_a_place_that_the_person_cannot_find_looks_like_one_that_does_not_exist(sara, web):
    refused = [caller(sara)("POST", MINE, body(places=[{"project": str(id)}])) for id in (web.id, uuid.uuid4())]
    assert [answer.status_code for answer in refused] == [404, 404]
    assert refused[0].content == refused[1].content
    give(sara, "reader", {"project": web.id})
    place = {"project": str(web.id)}
    made = make(sara, places=[place, place])
    assert made["places"] == [{"kind": "project", "id": str(web.id), "label": "Website"}]


@pytest.mark.feature("audit")
def test_name_areas_and_places_can_be_changed_and_the_end_cannot(sara, web):
    give(sara, "reader", {"project": web.id})
    made, call = make(sara), caller(sara)
    changed = call(
        "PATCH",
        f"{MINE}{made['id']}/",
        {"name": "Nightly", "areas": {"docs": "write"}, "places": [{"project": str(web.id)}], "expires_at": None},
    ).json()
    assert (changed["name"], changed["areas"], changed["expires_at"]) == (
        "Nightly",
        {"docs": "write"},
        made["expires_at"],
    )
    assert "secret" not in changed
    [entry] = AuditEntry.objects.filter(action="token.changed")
    assert (entry.before["name"], entry.after["name"]) == ("Reports", "Nightly")
    assert entry.after["areas"] == ["docs.write"]


def test_a_rotation_gives_a_new_secret_and_ends_the_old_one(sara):
    call = caller(sara)
    for old_ends, hours in (("now", 0), ("in_a_day", 24)):
        made = make(sara)
        rotated = call("POST", f"{MINE}{made['id']}/rotate/", {"old_secret_ends": old_ends, "expires_at": None}).json()
        assert rotated["secret"] != made["secret"] and rotated["expires_at"] is None
        old = TokenSecret.objects.get(digest=secret.digest(made["secret"]))
        assert abs(old.ends_at - timezone.now() - timedelta(hours=hours)) < timedelta(minutes=1)
        assert len(rotated["secrets"]) == (2 if hours else 1)


def test_the_old_secret_never_lasts_longer_than_it_would_have(sara):
    end = timezone.now() + timedelta(hours=2)
    made = make(sara, expires_at=end.isoformat())
    address = f"{MINE}{made['id']}/rotate/"
    caller(sara)("POST", address, {"old_secret_ends": "in_a_day", "expires_at": in_days(5)})
    assert TokenSecret.objects.get(digest=secret.digest(made["secret"])).ends_at == end
    caller(sara)("POST", address, {"old_secret_ends": "now", "expires_at": in_days(5)})
    assert TokenSecret.objects.filter(ends_at=None).count() == 1
    assert TokenSecret.objects.get(digest=secret.digest(made["secret"])).ends_at < end


def test_a_revoked_token_is_over_for_good(sara):
    made, call = make(sara), caller(sara)
    address = f"{MINE}{made['id']}/"
    assert call("DELETE", address).json() == {"goes_on": []}
    assert call("GET", MINE).json()["results"] == []
    assert call("DELETE", address).status_code == 404
    assert call("PATCH", address, {"name": "x"}).status_code == 404
    assert call("POST", address + "rotate/", {"old_secret_ends": "now", "expires_at": None}).status_code == 404


def test_somebody_elses_token_does_not_exist(sara, huda):
    made = make(huda)
    call, address = caller(sara), f"{MINE}{made['id']}/"
    unknown = call("DELETE", f"{MINE}{uuid.uuid4()}/")
    for answer in (call("DELETE", address), call("PATCH", address, {"name": "x"})):
        assert (answer.status_code, answer.content) == (404, unknown.content)
    assert call("GET", "tokens/").status_code == 403
    assert call("DELETE", f"tokens/{made['id']}/").status_code == 403


@pytest.mark.feature("audit")
def test_an_admin_sees_every_token_without_its_secret_and_revokes_any(sara, huda, web):
    give(sara, "reader", {"project": web.id})
    made, call = make(sara, places=[{"project": str(web.id)}]), caller(huda)
    answer = call("GET", "tokens/")
    [row] = answer.json()["results"]
    assert (row["person"]["display_name"], row["state"], row["areas"]) == ("Sara", "live", {"work": "read"})
    assert row["places"][0]["id"] == str(web.id)
    assert made["secret"] not in answer.content.decode() and "secret" not in row
    assert call("DELETE", f"tokens/{made['id']}/").status_code == 204
    assert call("GET", "tokens/").json()["results"] == []
    [entry] = AuditEntry.objects.filter(action="token.revoked")
    assert (entry.actor_id, entry.before["person"]) == (huda.id, str(sara.id))
    shown = call("GET", "audit/?action=token.revoked").json()["results"][0]
    assert shown["sentence"] == "Huda revoked the access token “Reports” of Sara."


@pytest.mark.feature("people")
def test_a_closed_account_loses_its_tokens_for_good(sara, huda):
    make(sara)
    with changes.change(huda, "test") as ch:
        deactivation.deactivate(ch, sara)
    assert Token.objects.get().revoked_at
    with changes.change(huda, "test") as ch:
        deactivation.reactivate(ch, sara)
    assert caller(sara)("GET", MINE).json()["results"] == []


@pytest.mark.feature("audit")
def test_switching_tokens_off_says_how_many_it_pauses_and_revokes_none(sara, huda):
    make(sara), make(huda)
    call = caller(huda)
    asked = call("PUT", SETTINGS, rules(on=False))
    assert (asked.status_code, asked.json()["code"]) == (409, "tokens_affected")
    assert asked.json()["details"] == {"paused": 2, "shortened": 0, "ended": 0}
    assert OrgSettings.get().personal_tokens
    assert call("PUT", SETTINGS, rules(on=False, confirm=True)).json() == rules(on=False)
    assert [row["state"] for row in caller(sara)("GET", MINE).json()["results"]] == ["paused"]
    refused = caller(sara)("POST", MINE, body())
    assert (refused.status_code, refused.json()["code"]) == (403, "tokens_off")
    assert call("PUT", SETTINGS, rules()).status_code == 200
    assert [row["state"] for row in caller(sara)("GET", MINE).json()["results"]] == ["live"]
    assert AuditEntry.objects.filter(action="token.settings_changed").count() == 2


def test_a_shorter_lifetime_holds_for_new_tokens_and_for_those_there_are(sara, huda):
    old, far, near = make(sara), make(sara, expires_at=None), make(sara, expires_at=in_days(3))
    TokenSecret.objects.filter(token=old["id"]).update(created_at=timezone.now() - timedelta(days=20))
    call = caller(huda)
    asked = call("PUT", SETTINGS, rules(days=7)).json()
    assert asked["details"] == {"paused": 0, "shortened": 1, "ended": 1}
    assert call("PUT", SETTINGS, rules(days=7, confirm=True)).status_code == 200
    ends = {str(token.id): token.expires_at for token in Token.objects.all()}
    assert ends[old["id"]] < timezone.now() < ends[far["id"]] <= timezone.now() + timedelta(days=7)
    assert ends[near["id"]].isoformat() == near["expires_at"].replace("Z", "+00:00")

    for expires_at in (None, in_days(8)):
        refused = caller(sara)("POST", MINE, body(expires_at=expires_at))
        assert (refused.status_code, refused.json()["code"]) == (422, "token_too_long")
    assert caller(sara)("POST", MINE, body(expires_at=in_days(7))).status_code == 201
    # Nothing changes for anybody, so nothing is asked.
    assert call("PUT", SETTINGS, rules(days=30)).status_code == 200


def test_everybody_reads_the_rules_and_only_an_admin_changes_them(sara):
    call = caller(sara)
    assert call("GET", SETTINGS).json() == rules()
    assert call("PUT", SETTINGS, rules(on=False)).status_code == 403


def test_the_areas_have_names_in_both_languages(sara):
    rows = caller(sara)("GET", MINE + "areas/").json()["results"]
    assert [row["area"] for row in rows] == list(areas.AREAS)
    assert next(row for row in rows if row["area"] == "audit")["levels"] == ["read"]
    for locale in i18n.LOCALES:
        assert all(row["name"] and row["about"] for row in areas.shown(locale))


def test_only_people_have_tokens_of_their_own(workspace, make_user):
    with pytest.raises(Exception, match="forbidden"):
        service.make(make_user("bot@example.com", is_bot=True), name="x", areas={}, places=None, expires_at=None)
