# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.db import connection, transaction
from django.test import override_settings

from orgdesk.ins import dashboard_pdf
from orgdesk.tests.canary.calls import all_calls
from orgdesk.tests.canary.fixture import build_canary
from orgdesk.tests.canary.personas import PERSONAS
from orgdesk.tests.canary.sweep import copy_database, drop_database, sweeper
from plane.celery import app

# Plane keeps some answers for hours, which would hide that they change.
NO_CACHE = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}


def _pdf_of(model):
    """The sweep runs no live server. Its stand-in answers with the whole report model, which is everything the PDF
    would show, so the sweep reads it for what a person must not see. The first line of `meta`, the minute the numbers
    were read, changes from one call to the next."""
    meta = [{**model["meta"][0], "value": "time"}, *model["meta"][1:]]
    return b"%PDF " + json.dumps({**model, "meta": meta}, ensure_ascii=False).encode()


@pytest.fixture(scope="package")
def canary(django_db_setup, django_db_blocker):
    """The marked content, once for the whole folder, in a copy of the database that is thrown away at the end."""
    with (
        django_db_blocker.unblock(),
        pytest.MonkeyPatch.context() as patch,
        override_settings(CACHES=NO_CACHE),
    ):
        patch.setattr(app, "send_task", lambda *args, **kwargs: None)
        patch.setattr(dashboard_pdf, "render", _pdf_of)
        original = connection.settings_dict["NAME"]
        marked = f"{original}_canary"
        copy_database(original, marked)
        patch.setitem(connection.settings_dict, "NAME", marked)
        with transaction.atomic():
            content = build_canary()
        yield content
        connection.close()
        drop_database(marked)


@pytest.fixture(scope="package")
def clients(canary):
    with transaction.atomic():
        return {name: build(canary) for name, build in PERSONAS.items()}


@pytest.fixture(scope="package")
def calls(canary):
    return list(all_calls(canary))


@pytest.fixture(scope="package")
def ask_all(clients, calls):
    with sweeper(clients, calls) as ask_all:
        yield ask_all


@pytest.fixture(scope="package")
def answers(ask_all):
    """What every kind of person gets from every call."""
    return ask_all()
