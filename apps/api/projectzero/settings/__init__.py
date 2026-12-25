# SPDX-License-Identifier: AGPL-3.0-only

import importlib
import os
from ipaddress import ip_network
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

APPS = ("core", "org", "items", "req", "ins", "auto", "proj", "ai", "forms", "api", "mcp")

TRUSTED_PROXY = "projectzero.core.middleware.TrustedProxyMiddleware"
ACCESS_TOKENS = "projectzero.org.tokens.signin.TokenMiddleware"
DEEP_JSON = "projectzero.core.middleware.DeepJsonMiddleware"
ROUTE_GATE = "projectzero.org.gate.middleware.RouteGateMiddleware"
PUBLIC_FORM = "projectzero.org.tokens.outside.PublicFormMiddleware"
JSON_ONLY = "django_redis.serializers.json.JSONSerializer"
RELEASES = "https://api.github.com/repos/AnmarHani/ProjectZero/releases/latest"


# The values in the example files, and old defaults. Everybody can read them. `apps/live/src/env.ts` refuses its own.
KNOWN_SECRETS = {
    "SECRET_KEY": (
        "60gp0byfz2dvffa45cxl20p1scy9xbpf6d8c5y0geejgkyp1b5",
        "change-this-key-on-deployment",
    ),
    "POSTGRES_PASSWORD": ("plane",),
    "RABBITMQ_PASSWORD": ("plane", "guest"),
    "AWS_SECRET_ACCESS_KEY": ("secret-key",),
}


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


def refuse_known_secrets(settings):
    """Stop a server that would start with a password or key that everybody can read."""
    queue = settings.get("AMQP_URL")
    used = {
        "SECRET_KEY": [settings["SECRET_KEY"]],
        # Also when it is written in DATABASE_URL.
        "POSTGRES_PASSWORD": [database.get("PASSWORD") for database in settings["DATABASES"].values()],
        "RABBITMQ_PASSWORD": [urlsplit(queue).password if queue else settings["RABBITMQ_PASSWORD"]],
        "AWS_SECRET_ACCESS_KEY": [settings["AWS_SECRET_ACCESS_KEY"]],
    }
    if known := [name for name, values in used.items() if set(values) & set(KNOWN_SECRETS[name])]:
        raise ImproperlyConfigured(
            f"The server does not start, because everybody can read these values: {', '.join(known)}. They come from "
            "the example files or are old defaults. Set your own, as deployments/projectzero/README.md describes."
        )


def networks(text):
    """The address ranges in `TRUSTED_PROXIES`, separated by spaces as Caddy wants them."""
    return [ip_network(part, strict=False) for part in text.split()]


def logging_of(planes):
    """Plane starts Django twice, and its logging then switched off every logger that was there from the first start:
    all of ours and the one that reports a crashed request."""
    console = {"handlers": ["console"], "propagate": False}
    return {
        **planes,
        "disable_existing_loggers": False,
        "loggers": {
            **planes["loggers"],
            "projectzero": {"level": "INFO", **console},
            "django.request": {"level": "ERROR", **console},
            # `plane.api.request` has a line for each request already.
            "uvicorn.access": {"level": "WARNING", "handlers": [], "propagate": False},
        },
    }


def extend(settings):
    """Add ProjectZero to a module of Plane settings. Plane's own lists are copied, never changed in place."""
    settings["INSTALLED_APPS"] = [*settings["INSTALLED_APPS"], *(f"projectzero.{app}" for app in APPS)]
    settings["ROOT_URLCONF"] = "projectzero.urls"

    templates = [dict(engine) for engine in settings["TEMPLATES"]]
    templates[0]["DIRS"] = ["projectzero/templates", *templates[0]["DIRS"]]
    settings["TEMPLATES"] = templates

    # The gate needs the signed-in user, and must run before anything that can answer the request.
    middleware = [TRUSTED_PROXY, DEEP_JSON, *settings["MIDDLEWARE"]]
    middleware.insert(middleware.index("django.contrib.auth.middleware.AuthenticationMiddleware") + 1, ACCESS_TOKENS)
    middleware.insert(middleware.index("crum.CurrentRequestUserMiddleware") + 1, ROUTE_GATE)
    middleware.insert(middleware.index("django.middleware.gzip.GZipMiddleware") + 1, PUBLIC_FORM)
    settings["MIDDLEWARE"] = middleware

    # What the sign-in page asks for counts for the whole office behind one address. With Plane's 30 a minute, about ten
    # people could open it, and the next ones read that the app is not available.
    rest = settings["REST_FRAMEWORK"]
    rates = {**rest["DEFAULT_THROTTLE_RATES"], "anon": "600/minute"}
    settings["REST_FRAMEWORK"] = {**rest, "DEFAULT_THROTTLE_RATES": rates}

    # Without a serializer the cache uses pickle, and reading a pickle can run code. So whoever could write to the cache
    # could take over the server.
    settings["CACHES"] = {
        name: cache
        if not cache["BACKEND"].startswith("django_redis")
        else {**cache, "OPTIONS": {**cache.get("OPTIONS", {}), "SERIALIZER": JSON_ONLY}}
        for name, cache in settings["CACHES"].items()
    }

    if "LOGGING" in settings:
        settings["LOGGING"] = logging_of(settings["LOGGING"])

    settings["EMAIL_BACKEND"] = "projectzero.core.mail.backend.EmailBackend"
    settings["TRUSTED_PROXIES"] = networks(os.environ.get("TRUSTED_PROXIES", ""))
    settings["PZ_BACKUP_TARGET"] = os.environ.get("PZ_BACKUP_TARGET", "")
    settings["PZ_BACKUP_ENCRYPTED"] = bool(os.environ.get("PZ_BACKUP_ENCRYPTED"))
    settings["PZ_INVITATION_DAYS"] = int(os.environ.get("PZ_INVITATION_DAYS") or 7)
    settings["PZ_EMERGENCY_HOURS"] = int(os.environ.get("PZ_EMERGENCY_HOURS") or 24)
    settings["PZ_TOKEN_CALLS_PER_MINUTE"] = int(os.environ.get("PZ_TOKEN_CALLS_PER_MINUTE") or 300)
    settings["PZ_TLS"] = os.environ.get("PZ_TLS") or "proxy"
    settings["PZ_RELEASES_URL"] = os.environ.get("PZ_RELEASES_URL") or RELEASES
    settings["PZ_RELEASES_TOKEN"] = os.environ.get("PZ_RELEASES_TOKEN", "")
    # The updater, a service of its own, and the folder where the app leaves it a request and reads how it goes.
    settings["PZ_UPDATER"] = os.environ.get("PZ_UPDATER") == "1"
    settings["PZ_UPDATES_FOLDER"] = "/updates"
