# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client

from orgdesk.core import hooks
from orgdesk.core.audit_models import AuditEntry

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-07.1")]

ADDRESS = "/api/od/settings/organization/"


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def client(sara):
    client = Client()
    client.force_login(sara)
    return client


@pytest.fixture
def put(client):
    return lambda **values: client.put(ADDRESS, json.dumps(values), "application/json")


@pytest.fixture
def allowed(monkeypatch):
    monkeypatch.setitem(
        hooks._hooks,
        "can",
        lambda user_id, *asked: asked == ("org.settings.manage", {"organization": True}),
    )


def test_changing_them(put, client, allowed, workspace):
    answer = put(default_locale="ar", timezone="Asia/Riyadh", currency="SAR")
    assert answer.status_code == 200
    assert answer.json() == {"default_locale": "ar", "timezone": "Asia/Riyadh", "currency": "SAR", "source_url": ""}
    assert client.get(ADDRESS).json() == answer.json()
    workspace.refresh_from_db()
    assert workspace.timezone == "Asia/Riyadh"

    put(default_locale="ar", currency="EUR")
    put(currency="EUR")
    entries = AuditEntry.objects.filter(action="org.settings_changed").order_by("at")
    assert [(entry.before, entry.after) for entry in entries] == [
        (
            {"default_locale": "en", "timezone": "UTC", "currency": "USD"},
            {"default_locale": "ar", "timezone": "Asia/Riyadh", "currency": "SAR"},
        ),
        ({"currency": "SAR"}, {"currency": "EUR"}),
    ]


@pytest.mark.parametrize(
    "wrong",
    [
        {"default_locale": "fr"},
        {"timezone": "Riyadh"},
        {"currency": "euro"},
        {"source_url": "javascript:alert(1)"},
    ],
)
def test_what_is_refused(put, allowed, wrong):
    answer = put(**wrong)
    assert answer.status_code == 422
    assert list(answer.json()["details"]["fields"]) == list(wrong)


def test_everybody_reads_them_and_few_change_them(put, client):
    assert client.get(ADDRESS).status_code == 200
    assert put(currency="EUR").status_code == 403
    assert Client().get(ADDRESS).status_code == 401
