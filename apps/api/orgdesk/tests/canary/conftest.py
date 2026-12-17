# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.db import transaction
from django.test import override_settings

from orgdesk.tests.canary.calls import all_calls
from orgdesk.tests.canary.fixture import build_canary
from orgdesk.tests.canary.personas import PERSONAS
from orgdesk.tests.canary.sweep import ask_all
from plane.celery import app

# Plane keeps some answers for hours, which would hide that they change.
NO_CACHE = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}


@pytest.fixture(scope="package")
def canary(django_db_setup, django_db_blocker):
    """The marked content, once for the whole folder. Everything is undone at the end."""
    with (
        django_db_blocker.unblock(),
        pytest.MonkeyPatch.context() as patch,
        override_settings(CACHES=NO_CACHE),
        transaction.atomic(),
    ):
        patch.setattr(app, "send_task", lambda *args, **kwargs: None)
        yield build_canary()
        transaction.set_rollback(True)


@pytest.fixture(scope="package")
def clients(canary):
    return {name: build(canary) for name, build in PERSONAS.items()}


@pytest.fixture(scope="package")
def calls(canary):
    return list(all_calls(canary))


@pytest.fixture(scope="package")
def answers(clients, calls):
    """What every kind of person gets from every call."""
    return ask_all(clients, calls)
