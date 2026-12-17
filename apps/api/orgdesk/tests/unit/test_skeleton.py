# SPDX-License-Identifier: AGPL-3.0-only

import json
import os
import subprocess
import sys

import pytest
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, connection, transaction
from django.http import Http404
from django.test import RequestFactory
from django.urls import resolve
from rest_framework.response import Response

from orgdesk.core import errors, hooks, i18n, routing
from orgdesk.core.models import OrgSettings
from orgdesk.core.views import OdAPIView
from orgdesk.settings import APPS, ROUTE_GATE, TRUSTED_PROXY

pytestmark = pytest.mark.unit


class TestSettings:
    def test_all_apps_are_installed_with_their_labels(self):
        assert {apps.get_app_config(f"od_{app}").name for app in APPS} == {f"orgdesk.{app}" for app in APPS}

    def test_middleware_runs_in_the_designed_order(self):
        order = settings.MIDDLEWARE
        assert order[0] == TRUSTED_PROXY
        assert order[order.index("crum.CurrentRequestUserMiddleware") + 1] == ROUTE_GATE

    def test_plane_settings_are_copied_not_changed(self):
        from plane.settings import common

        assert not any("orgdesk" in name for name in [*common.INSTALLED_APPS, *common.MIDDLEWARE])
        assert common.TEMPLATES[0]["DIRS"] == ["templates"]
        assert settings.TEMPLATES[0]["DIRS"] == ["orgdesk/templates", "templates"]

    @pytest.mark.parametrize("first", ["django.conf", "plane.wsgi", "plane.celery"])
    def test_settings_load_whichever_side_is_imported_first(self, first):
        code = (
            f"import {first}; from django.conf import settings; settings.INSTALLED_APPS; import django; django.setup();"
            "from plane.celery import app; app.loader.import_default_modules();"
            "print(settings.SETTINGS_MODULE, settings.ROOT_URLCONF, len(app.tasks) > 20)"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=os.environ)
        assert result.returncode == 0, result.stderr[-2000:]
        assert result.stdout.split() == ["orgdesk.settings.test", "orgdesk.urls", "True"]

    @pytest.mark.django_db
    def test_our_tests_use_their_own_database(self):
        assert connection.settings_dict["NAME"] == "test_orgdesk"


class TestRouting:
    def test_plane_addresses_still_reach_plane(self):
        assert resolve("/api/users/me/").func.__module__.startswith("plane.")

    def test_unknown_addresses_use_planes_404(self):
        from orgdesk import urls

        assert urls.handler404 == "plane.app.views.error_404.custom_404_view"

    def test_route_modules_are_found_and_declared(self, tmp_path, monkeypatch):
        for app, route in {"od_tmp_b": "second/", "od_tmp_a": "first/"}.items():
            folder = tmp_path / app / "routes"
            folder.mkdir(parents=True)
            (tmp_path / app / "__init__.py").touch()
            (folder / "__init__.py").touch()
            (folder / "feature.py").write_text(
                "from orgdesk.core.routing import od_path, plane_path\n"
                f"od_urlpatterns = [od_path({route!r}, print, 'x', returns_data=False, audit='a.b')]\n"
                f"plane_urlpatterns = [plane_path('api/taken/' + {route!r}, print, 'y', ai_assisted=True)]\n"
            )
        monkeypatch.syspath_prepend(tmp_path)
        monkeypatch.setattr(routing, "DECLARED", {})
        packages = ["od_tmp_b", "od_tmp_a"]
        try:
            assert [str(p.pattern) for p in routing.collect("od_urlpatterns", packages)] == ["first/", "second/"]
            assert len(routing.collect("plane_urlpatterns", packages)) == 2
        finally:
            for name in [name for name in sys.modules if name.startswith("od_tmp_")]:
                del sys.modules[name]
        assert routing.DECLARED["api/od/first/"] == {"returns_data": False, "audit": "a.b", "ai_assisted": False}
        assert routing.DECLARED["api/taken/first/"] == {"returns_data": True, "audit": None, "ai_assisted": True}


class TestViews:
    @pytest.mark.parametrize("rule", [None, "", "everyone", "org.people.mange"])
    def test_a_view_without_a_valid_access_rule_cannot_be_built(self, rule):
        view = type("View", (OdAPIView,), {"access_rule": rule})
        with pytest.raises(ImproperlyConfigured):
            view.as_view()

    @pytest.mark.django_db
    @pytest.mark.parametrize(
        ("error", "status", "code"),
        [
            (errors.NotFound(), 404, "not_found"),
            (errors.Refused(), 403, "forbidden"),
            (errors.Conflict(), 409, "conflict"),
            (errors.Invalid(details={"title": "missing"}), 422, "invalid"),
            (Http404("SEC-12"), 404, "not_found"),
        ],
    )
    def test_errors_have_the_documented_body(self, error, status, code):
        def get(self, request):
            raise error

        view = type("View", (OdAPIView,), {"access_rule": "open", "get": get}).as_view()
        response = view(RequestFactory().get("/"))
        body = json.loads(response.content)
        assert response.status_code == status
        assert body == {
            "code": code,
            "message": i18n.t(f"errors.{code}", "en"),
            "details": getattr(error, "details", {}),
        }

    @pytest.mark.django_db
    def test_missing_and_closed_items_look_the_same(self):
        request = RequestFactory().get("/")
        closed = type("View", (OdAPIView,), {"access_rule": "open", "get": _raise(errors.NotFound())}).as_view()
        missing = type("View", (OdAPIView,), {"access_rule": "open", "get": _raise(Http404("no SEC-12"))}).as_view()
        assert closed(request).content == missing(request).content == errors.not_found_response(request).content

    @pytest.mark.django_db
    @pytest.mark.parametrize(("rule", "status"), [("open", 200), ("signed_in", 401), ("org.people.manage", 401)])
    def test_only_open_views_answer_without_a_session(self, rule, status):
        view = type("View", (OdAPIView,), {"access_rule": rule, "get": lambda self, request: Response({})}).as_view()
        assert view(RequestFactory().get("/")).status_code == status


def _raise(error):
    def get(self, request):
        raise error

    return get


class TestLanguage:
    def test_names_fall_back_to_the_other_language(self):
        assert i18n.label("IT", "تقنية المعلومات", "ar") == "تقنية المعلومات"
        assert i18n.label("IT", "", "ar") == "IT"
        assert i18n.label("", "تقنية المعلومات", "en") == "تقنية المعلومات"

    def test_errors_answer_in_the_callers_language(self, make_user):
        request = RequestFactory().get("/")
        request.user = make_user("huda@example.com", language="ar")
        assert json.loads(errors.not_found_response(request).content)["message"] == i18n.t("errors.not_found", "ar")

    def test_a_language_we_do_not_offer_falls_back_to_the_organizations(self, make_user):
        OrgSettings.objects.create(default_locale="ar")
        assert i18n.locale_of(make_user("jean@example.com", language="fr")) == "ar"
        assert i18n.locale_of(None) == "ar"


@pytest.mark.django_db
def test_there_is_only_one_row_of_organization_settings():
    assert OrgSettings.get().pk == OrgSettings.get().pk
    with pytest.raises(IntegrityError), transaction.atomic():
        OrgSettings.objects.create(id="11111111-1111-4111-8111-111111111111")


class TestHooks:
    @pytest.fixture(autouse=True)
    def empty(self, monkeypatch):
        monkeypatch.setattr(hooks, "_hooks", {})

    @pytest.mark.fr("FR-04.13")
    @pytest.mark.parametrize(
        ("name", "args"), [("can_open", ("user", "item")), ("can", ("user", "project.read", {"project": "p"}))]
    )
    def test_access_is_refused_while_nobody_answers(self, name, args):
        assert hooks.call(name, *args, default=False) is False

    def test_a_registered_function_answers(self):
        hooks.register("can_open", lambda user_id, item_id: item_id == "mine")
        assert hooks.call("can_open", "user", "mine", default=False) is True
        assert hooks.call("can_open", "user", "theirs", default=False) is False

    def test_a_second_answer_to_the_same_question_is_refused(self):
        hooks.register("can_open", lambda user_id, item_id: False)
        with pytest.raises(ValueError, match="can_open"):
            hooks.register("can_open", lambda user_id, item_id: True)
