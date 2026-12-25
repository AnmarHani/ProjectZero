# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (imported pytest fixtures)

"""A token is made or gets a new secret while its person is deactivated or loses a role, each in a connection of its
own. Whoever comes second waits, and nothing that works is left either way."""

from threading import Thread

import pytest
from django.db import connection, transaction

from projectzero.core.errors import PzError
from projectzero.org import changes, deactivation, grants
from projectzero.org.models import Token
from projectzero.org.tokens import service
from projectzero.tests import service_accounts
from projectzero.tests.desk import caller
from projectzero.tests.give import ORG, give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import token
from plane.db.models import User

pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("access", "security")]


@pytest.mark.parametrize("comes_first", ["token", "deactivation"])
@pytest.mark.parametrize("what", ["make", "rotate"])
def test_no_token_outlives_the_deactivation(workspace, make_user, what, comes_first):
    sara = make_user("sara@example.com", display_name="Sara")
    before = token(sara)[0]
    outcome = {}

    def with_token():
        if what == "make":
            token(sara)
        else:
            service.rotate(sara, before.id, old_ends="now", expires_at=None)

    def deactivate():
        with changes.change(workspace.owner, "test") as ch:
            deactivation.deactivate(ch, User.objects.get(id=sara.id))

    def later(act):
        try:
            act()
            outcome["later"] = "done"
        except PzError as error:
            outcome["later"] = error.status
        finally:
            connection.close()

    acts = [with_token, deactivate]
    first, second = acts if comes_first == "token" else reversed(acts)
    thread = Thread(target=later, args=(second,))
    with transaction.atomic():
        first()
        thread.start()
        thread.join(0.5)
        assert thread.is_alive(), "it did not wait"
    thread.join(20)
    refused = {"make": 403, "rotate": 404}[what]
    assert outcome == {"later": "done" if comes_first == "token" else refused}
    assert not User.objects.get(id=sara.id).is_active
    assert Token.objects.exists() and not Token.objects.filter(revoked_at=None).exists()


@pytest.mark.parametrize("comes_first", ["token", "loss"])
def test_no_token_from_somebody_who_loses_the_role_meanwhile(office, make_user, comes_first):
    """Nadia may see to service accounts and edits in Website, as the account does. The call has asked for the right to
    see to them before it waits, and what it read then no longer counts."""
    nadia = make_user("nadia@office.example.com", display_name="Nadia")
    give(nadia, ["org.service_accounts.manage"], ORG)
    here = give(nadia, "editor", {"project": office.web.id})
    give(office.adam, "admin", ORG)
    shop = service_accounts.make(nadia)
    give(shop, "editor", {"project": office.web.id})
    call, outcome = caller(nadia), {}
    body = {"name": "x", "areas": {"work": "write"}, "places": None, "expires_at": None}

    def make():
        answer = call("POST", f"service-accounts/{shop.id}/tokens/", body)
        return answer.status_code, answer.json().get("code")

    def lose():
        with changes.change(office.adam, "test") as ch:
            grants.revoke(ch, here)
        return "done"

    def later(act):
        try:
            outcome["later"] = act()
        finally:
            connection.close()

    acts = [make, lose]
    first, second = acts if comes_first == "token" else reversed(acts)
    thread = Thread(target=later, args=(second,))
    with transaction.atomic():
        outcome["first"] = first()
        thread.start()
        thread.join(1)
        assert thread.is_alive(), "it did not wait"
    thread.join(20)
    if comes_first == "token":
        assert outcome == {"first": (201, None), "later": "done"}
    else:
        assert outcome == {"first": "done", "later": (403, "service_account_has_more")}
    assert Token.objects.filter(account=shop).exists() == (comes_first == "token")
