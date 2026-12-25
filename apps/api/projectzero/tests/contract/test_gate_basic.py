# SPDX-License-Identifier: AGPL-3.0-only

import logging

import pytest
from django.http import HttpResponse
from django.test import Client, RequestFactory
from django.urls import path

from projectzero.core.errors import not_found_response
from projectzero.settings import ROUTE_GATE

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]


def undecided(request):
    return HttpResponse("secret")


# Used as the URL file of one test.
urlpatterns = [path("new-in-plane/", undecided)]
handler404 = "plane.app.views.error_404.custom_404_view"

SLUG = "/api/workspaces/northwind/"
DISABLED = [
    ("get", f"{SLUG}webhooks/"),
    ("post", "/api/users/api-tokens/"),
    ("post", "/api/workspaces/"),
    ("delete", SLUG),
    ("delete", "/api/users/me/"),
    ("post", f"{SLUG}members/leave/"),
    ("get", "/api/unsplash/"),
    ("post", f"{SLUG}ai-assistant/"),
    ("post", f"{SLUG}projects/11111111-1111-4111-8111-111111111111/ai-assistant/"),
    ("post", "/auth/magic-generate/"),
    ("get", "/auth/github/"),
    ("post", "/auth/spaces/sign-in/"),
    ("get", "/api/public/anchor/abc/settings/"),
    ("options", f"{SLUG}views/11111111-1111-4111-8111-111111111111/"),
    ("options", "/api/users/me/"),
]


@pytest.mark.parametrize(("method", "url"), DISABLED)
def test_a_closed_address_does_not_exist_for_anybody(method, url, workspace, console):
    expected = not_found_response(RequestFactory().get("/")).content
    for client in (Client(), console["person"], console["admin"]):
        response = getattr(client, method)(url)
        assert (response.status_code, response.content) == (404, expected)


@pytest.mark.feature("views")
def test_workspace_view_replacement_requires_a_session_and_hides_the_view_from_nonmembers(workspace, console):
    url = f"{SLUG}views/11111111-1111-4111-8111-111111111111/"
    assert Client().put(url, {}, content_type="application/json").status_code == 401
    expected = not_found_response(RequestFactory().get("/")).content
    for client in (console["person"], console["admin"]):
        response = client.put(url, {"name": "Changed"}, content_type="application/json")
        assert (response.status_code, response.content) == (404, expected)


def test_an_address_without_a_decision_is_closed_and_reported(settings, caplog, make_user):
    settings.ROOT_URLCONF = __name__
    client = Client()
    client.force_login(make_user("sara@example.com"))
    with caplog.at_level(logging.ERROR, logger="projectzero.gate"):
        response = client.get("/new-in-plane/")
    assert response.status_code == 404
    assert b"secret" not in response.content
    assert "GET new-in-plane/" in caplog.text


def test_without_a_session_the_answer_is_the_same_as_planes(settings):
    with_gate = Client().get("/api/users/me/")
    settings.MIDDLEWARE = [name for name in settings.MIDDLEWARE if name != ROUTE_GATE]
    plain = Client().get("/api/users/me/")
    assert (with_gate.status_code, with_gate.json()) == (plain.status_code, plain.json())
    assert with_gate.status_code == 401


def test_a_signed_in_person_reaches_plane(make_user):
    client = Client()
    client.force_login(make_user("sara@example.com"))
    assert client.get("/api/users/me/").json()["email"] == "sara@example.com"


def test_open_addresses_need_no_session():
    assert Client().get("/").status_code == 200
    assert Client().get("/auth/get-csrf-token/").status_code == 200


def test_the_console_is_for_instance_admins(console):
    url = "/api/instances/configurations/"
    assert Client().get(url).status_code == 401
    assert console["person"].get(url).status_code == 404
    assert console["admin"].get(url).status_code == 200
