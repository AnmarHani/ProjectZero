# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.core.cache import cache

from projectzero.ai import config
from projectzero.core import audit, secrets
from projectzero.core.audit_models import AuditEntry
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import encrypt_data
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.instance_config_variables import instance_config_variables

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("email")]

URL = "/api/instances/configurations/"
SECRETS = [item["key"] for item in instance_config_variables if item["is_encrypted"]]
STORED = {
    "EMAIL_HOST": "mail.example.com",
    "EMAIL_PORT": "587",
    "EMAIL_USE_TLS": "1",
    "EMAIL_USE_SSL": "0",
    "LLM_BASE_URL": "http://ai.example.com:8080",
    "GOOGLE_CLIENT_ID": "client-1",
    **{key: f"stored-{key}" for key in SECRETS},
}
PAIRS = pytest.mark.parametrize(
    ("place", "secret"),
    [
        ("EMAIL_HOST", "EMAIL_HOST_PASSWORD"),
        pytest.param("LLM_BASE_URL", "LLM_API_KEY", marks=pytest.mark.feature("ai_connections")),
        ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"),
    ],
)


@pytest.fixture(autouse=True)
def stored():
    cache.delete(URL)
    InstanceConfiguration.objects.create(key="LLM_BASE_URL", category="AI", value="")
    for item in instance_config_variables:
        InstanceConfiguration.objects.create(
            key=item["key"], category=item["category"], is_encrypted=item["is_encrypted"], value=""
        )
    for key, value in STORED.items():
        value = encrypt_data(value) if key in SECRETS else value
        InstanceConfiguration.objects.filter(key=key).update(value=value)


@pytest.fixture
def admin(console):
    return console["admin"]


@pytest.fixture
def save(admin):
    def send(**values):
        response = admin.patch(URL, values, content_type="application/json")
        assert response.status_code == 200
        return response

    return send


def rows(response):
    return {row["key"]: row for row in response.json()}


@pytest.mark.feature("ai_connections")
def test_no_stored_secret_is_ever_returned(admin):
    InstanceConfiguration.objects.filter(key="GITEA_CLIENT_SECRET").update(value=None)
    for response in (admin.get(URL), admin.get(URL)):  # the second one comes from Plane's cache
        assert b"stored-" not in response.content
        shown = rows(response)
        assert {key: (shown[key]["value"], shown[key]["is_set"]) for key in SECRETS} == {
            key: ("", key != "GITEA_CLIENT_SECRET") for key in SECRETS
        }
        assert shown["EMAIL_HOST"]["value"] == "mail.example.com"
        assert "is_set" not in shown["EMAIL_HOST"]


@PAIRS
@pytest.mark.parametrize("empty", ["", "  ", None])
def test_an_empty_secret_keeps_the_stored_one(save, place, secret, empty):
    # The console sends its whole form, with the address as it was.
    response = save(**{place: STORED[place], secret: empty})
    assert rows(response)[secret]["is_set"] is True
    assert secrets.get_value(secret) == f"stored-{secret}"


@PAIRS
@pytest.mark.parametrize("secret_is_sent_empty", [False, True])
def test_a_new_address_without_its_secret_deletes_the_stored_one(save, place, secret, secret_is_sent_empty):
    body = {place: "elsewhere.example.net"} | ({secret: ""} if secret_is_sent_empty else {})
    assert rows(save(**body))[secret]["is_set"] is False
    assert secrets.get_value(place) == "elsewhere.example.net"
    assert [key for key in SECRETS if not secrets.is_set(key)] == [secret]


@PAIRS
def test_a_new_address_with_a_new_secret_stores_both(save, place, secret):
    response = save(**{place: "elsewhere.example.net", secret: " typed-now "})
    assert b"typed-now" not in response.content
    assert rows(response)[secret]["is_set"] is True
    assert (secrets.get_value(place), secrets.get_value(secret)) == ("elsewhere.example.net", "typed-now")


@pytest.mark.parametrize(("key", "value"), [("EMAIL_PORT", 465), ("EMAIL_USE_TLS", "0"), ("EMAIL_USE_SSL", "1")])
def test_the_port_and_the_security_belong_to_the_email_server(save, key, value):
    save(**{key: value})
    assert not secrets.is_set("EMAIL_HOST_PASSWORD")


def test_other_changes_keep_the_secret(save):
    save(EMAIL_HOST_USER="someone", EMAIL_FROM="desk@example.com", LLM_MODEL="qwen", IS_GOOGLE_ENABLED="1")
    assert all(secrets.is_set(key) for key in SECRETS)


def test_the_server_still_reads_what_it_needs(save, settings, monkeypatch):
    settings.SKIP_ENV_VAR = True
    monkeypatch.setenv("EMAIL_HOST_PASSWORD", "from the environment")
    assert get_email_configuration()[2] == "stored-EMAIL_HOST_PASSWORD"
    assert config.get()["api_key"] == "stored-LLM_API_KEY"
    save(EMAIL_HOST="elsewhere.example.net", LLM_BASE_URL="http://elsewhere.example.net")
    assert get_email_configuration()[2] == "", "And not the one from the environment"
    assert config.get()["api_key"] == ""


@pytest.mark.feature("audit")
def test_a_console_change_is_recorded_by_name_only(save):
    save(EMAIL_HOST="elsewhere.example.net", EMAIL_PORT="587", LLM_API_KEY="typed-now", UNSPLASH_ACCESS_KEY="")
    (entry,) = AuditEntry.objects.values()
    assert (entry["action"], entry["target_type"]) == ("instance.configuration_changed", "instance")
    assert entry["actor_id"] is not None
    assert (entry["before"], entry["after"]) == (
        None,
        {"keys": ["EMAIL_HOST", "EMAIL_HOST_PASSWORD", "LLM_API_KEY"]},
    )
    assert "typed-now" not in str(entry)


def test_a_save_without_a_change_is_not_recorded(save):
    InstanceConfiguration.objects.filter(key="GITHUB_CLIENT_ID").update(value=None)
    save(EMAIL_HOST="mail.example.com", EMAIL_HOST_PASSWORD="", GITHUB_CLIENT_ID=None)
    assert not AuditEntry.objects.exists()


@pytest.fixture
def action(monkeypatch):
    monkeypatch.setattr(audit, "ACTIONS", dict(audit.ACTIONS))
    keys = ("keys", "EMAIL_HOST", "EMAIL_HOST_PASSWORD", "PZ_NEW")
    audit.register_action("test.settings_changed", "settings", keys=keys)
    return "test.settings_changed"


def test_our_settings_follow_the_same_rules(admin, make_user, action, django_capture_on_commit_callbacks):
    InstanceConfiguration.objects.filter(key="EMAIL_HOST_PASSWORD").delete(soft=False)
    sara = make_user("sara2@example.com")
    with django_capture_on_commit_callbacks(execute=True):
        secrets.set_values(sara, {"EMAIL_HOST_PASSWORD": "typed-now", "PZ_NEW": 7}, action=action)
    created = InstanceConfiguration.objects.get(key="EMAIL_HOST_PASSWORD")
    assert (created.is_encrypted, created.category) == (True, "SMTP")
    assert "typed-now" not in created.value
    assert (secrets.get_value("EMAIL_HOST_PASSWORD"), secrets.get_value("PZ_NEW")) == ("typed-now", "7")

    assert rows(admin.get(URL))["EMAIL_HOST"]["value"] == "mail.example.com"
    with django_capture_on_commit_callbacks(execute=True):
        secrets.set_values(sara, {"EMAIL_HOST": "elsewhere.example.net", "EMAIL_HOST_PASSWORD": ""}, action=action)
    assert not secrets.is_set("EMAIL_HOST_PASSWORD")
    assert rows(admin.get(URL))["EMAIL_HOST"]["value"] == "elsewhere.example.net", "Plane's cache is cleared"

    secrets.set_values(sara, {"EMAIL_HOST": "elsewhere.example.net", "EMAIL_HOST_PASSWORD": ""}, action=action)
    first, second = AuditEntry.objects.order_by("id").values()
    assert first["actor_id"] == sara.id
    assert (first["before"], first["after"]) == (
        {"PZ_NEW": None},
        {"keys": ["EMAIL_HOST_PASSWORD", "PZ_NEW"], "PZ_NEW": "7"},
    )
    assert (second["before"], second["after"]) == (
        {"EMAIL_HOST": "mail.example.com"},
        {"keys": ["EMAIL_HOST", "EMAIL_HOST_PASSWORD"], "EMAIL_HOST": "elsewhere.example.net"},
    )


def test_a_secret_that_can_no_longer_be_read_is_still_set(settings):
    settings.SECRET_KEY = "another key"
    assert secrets.is_set("EMAIL_HOST_PASSWORD")
    assert secrets.get_value("EMAIL_HOST_PASSWORD") == ""
    assert (secrets.is_set("PZ_UNKNOWN"), secrets.get_value("PZ_UNKNOWN")) == (False, "")
