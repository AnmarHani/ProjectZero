# SPDX-License-Identifier: AGPL-3.0-only

import importlib
import os
from ipaddress import ip_network

APPS = ("core", "org", "items", "req", "ins", "auto", "proj", "ai")

TRUSTED_PROXY = "orgdesk.core.middleware.TrustedProxyMiddleware"
ROUTE_GATE = "orgdesk.org.gate.middleware.RouteGateMiddleware"


def import_plane(settings_module):
    """Import the `plane` package while Django reads Plane's own settings.

    Importing `plane` starts its Celery app, which reads the settings. If Django is loading our settings at
    that moment, it would find them half built. Django drops the borrowed settings when ours are ready.
    Celery keeps the options it read here, so change those on `celery_app.conf`, not with CELERY_ settings.
    """
    ours = os.environ.get("DJANGO_SETTINGS_MODULE")
    os.environ["DJANGO_SETTINGS_MODULE"] = settings_module
    try:
        importlib.import_module("plane")
    finally:
        if ours is None:
            del os.environ["DJANGO_SETTINGS_MODULE"]
        else:
            os.environ["DJANGO_SETTINGS_MODULE"] = ours


def networks(text):
    """The address ranges in `TRUSTED_PROXIES`, separated by spaces as Caddy wants them."""
    return [ip_network(part, strict=False) for part in text.split()]


def extend(settings):
    """Add OrgDesk to a module of Plane settings. Plane's own lists are copied, never changed in place."""
    # Scout sends performance data to its maker.
    planes = [app for app in settings["INSTALLED_APPS"] if app != "scout_apm.django"]
    settings["INSTALLED_APPS"] = [*planes, *(f"orgdesk.{app}" for app in APPS)]
    settings["ROOT_URLCONF"] = "orgdesk.urls"

    templates = [dict(engine) for engine in settings["TEMPLATES"]]
    templates[0]["DIRS"] = ["orgdesk/templates", *templates[0]["DIRS"]]
    settings["TEMPLATES"] = templates

    # The gate needs the signed-in user, and must run before anything that can answer the request.
    middleware = [TRUSTED_PROXY, *settings["MIDDLEWARE"]]
    middleware.insert(middleware.index("crum.CurrentRequestUserMiddleware") + 1, ROUTE_GATE)
    settings["MIDDLEWARE"] = middleware

    settings["EMAIL_BACKEND"] = "orgdesk.core.mail.backend.EmailBackend"
    settings["TRUSTED_PROXIES"] = networks(os.environ.get("TRUSTED_PROXIES", ""))
    settings["OD_BACKUP_TARGET"] = os.environ.get("OD_BACKUP_TARGET", "")
    settings["OD_INVITATION_DAYS"] = int(os.environ.get("OD_INVITATION_DAYS") or 7)
    domains = os.environ.get("OD_GOOGLE_DOMAINS", "").lower().split(",")
    settings["OD_GOOGLE_DOMAINS"] = [domain.strip() for domain in domains if domain.strip()]
