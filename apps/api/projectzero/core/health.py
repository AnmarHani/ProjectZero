# SPDX-License-Identifier: AGPL-3.0-only

import logging

import redis
from django.conf import settings
from django.db import connection
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from plane.celery import app

logger = logging.getLogger("projectzero.health")

LIMIT = 2  # seconds


def _database():
    with connection.get_new_connection({**connection.get_connection_params(), "connect_timeout": LIMIT}) as database:
        database.execute("SELECT 1")


def _cache():
    ssl = settings.REDIS_SSL_KWARGS if settings.REDIS_URL.startswith("rediss://") else {}
    with redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=LIMIT, socket_timeout=LIMIT, **ssl) as cache:
        cache.ping()


def _broker():
    with app.connection_for_write(connect_timeout=LIMIT) as broker:
        broker.connect()


CHECKS = {"database": _database, "cache": _cache, "broker": _broker}


class Live(PzAPIView):
    """The process answers. Restart it when it does not."""

    access_rule = "open"
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        return Response({"status": "ok"})


class Ready(Live):
    """Everything a request needs can be reached. Send no visitors here while it cannot."""

    def get(self, request):
        checks = {name: _passes(name, check) for name, check in CHECKS.items()}
        ready = all(checks.values())
        # A missing backup target is a warning: visitors can still be served.
        checks["backup_target"] = bool(settings.PZ_BACKUP_TARGET)
        return Response({"status": "ok" if ready else "unavailable", "checks": checks}, status=200 if ready else 503)


def _passes(name, check):
    try:
        check()
    except Exception:
        logger.exception("Health check failed: %s", name)
        return False
    return True
