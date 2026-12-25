# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.test import Client

from projectzero.core import health

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("network")]


def test_live_answers_without_a_session_and_touches_nothing(django_assert_num_queries):
    with django_assert_num_queries(0):
        response = Client().get("/api/pz/health/live")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_ready_checks_the_services():
    response = Client().get("/api/pz/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": True, "cache": True, "broker": True, "backup_target": False},
    }


@pytest.mark.parametrize("setting", ["REDIS_URL", "broker"])
def test_ready_refuses_visitors_while_a_service_is_away(monkeypatch, settings, setting):
    if setting == "broker":
        name = "broker"
        monkeypatch.setattr(
            health.app, "connection_for_write", lambda **kw: health.app.connection("amqp://127.0.0.1:1")
        )
    else:
        name = "cache"
        settings.REDIS_URL = "redis://127.0.0.1:1"
    response = Client().get("/api/pz/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable" and body["checks"][name] is False
    assert "127.0.0.1" not in response.content.decode()


def test_the_load_balancer_may_ask_as_often_as_it_likes():
    client = Client()
    assert {client.get("/api/pz/health/live").status_code for _ in range(40)} == {200}
