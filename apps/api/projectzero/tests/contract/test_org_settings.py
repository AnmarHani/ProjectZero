# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client

from projectzero.core.audit_models import AuditEntry
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("arabic")]

ADDRESS = "/api/pz/settings/organization/"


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
def allowed(sara):
    give(sara, ["org.settings.manage"], ORG)


def test_changing_them(put, client, allowed, workspace):
    answer = put(default_locale="ar", timezone="Asia/Riyadh", currency="SAR")
    assert answer.status_code == 200
    changed = {"default_locale": "ar", "timezone": "Asia/Riyadh", "currency": "SAR"}
    # Scripts are off until somebody allows them.
    automations = {"automation_scripts": False, "automation_web": True, "automation_email_outside": True}
    assert answer.json() == {**changed, "source_url": "", **automations}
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


def test_what_automations_may_do_is_logged(put, allowed):
    put(automation_scripts=True)
    put(automation_web=False, automation_email_outside=False)
    entries = AuditEntry.objects.filter(action="org.settings_changed").order_by("at")
    off = {"automation_web": False, "automation_email_outside": False}
    assert [entry.after for entry in entries] == [{"automation_scripts": True}, off]


@pytest.mark.parametrize(
    "wrong",
    [
        {"default_locale": "fr"},
        {"timezone": "Riyadh"},
        {"currency": "euro"},
        {"source_url": "javascript:alert(1)"},
        {"automation_scripts": "maybe"},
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
