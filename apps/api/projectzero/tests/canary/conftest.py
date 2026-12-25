# SPDX-License-Identifier: AGPL-3.0-only

import json
from datetime import timedelta

import pytest
from django.core.cache.backends.dummy import DummyCache
from django.db import connection, transaction
from django.test import override_settings

from projectzero.ins import dashboard_pdf
from projectzero.req.content import files
from projectzero.req.service import comments
from projectzero.tests.canary.calls import all_calls
from projectzero.tests.canary.fixture import build_canary
from projectzero.tests.canary.personas import PERSONAS
from projectzero.tests.canary.sweep import copy_database, drop_database, sweeper
from projectzero.tests.storage import Storage
from plane.celery import app


# Plane keeps some answers for hours, which would hide that they change.
class SweepCache(DummyCache):
    """The real backend can invalidate all reader-specific keys. A cache that stores nothing has none."""

    def keys(self, pattern):
        return []

    def incr(self, key, delta=1, version=None):
        """The first of its hour, each time."""
        return delta


NO_CACHE = {"default": {"BACKEND": "projectzero.tests.canary.conftest.SweepCache"}}


def _pdf_of(model):
    """The sweep runs no live server. Its stand-in answers with the whole report model, which is everything the PDF
    would show, so the sweep reads it for what a person must not see. The first line of `meta`, the minute the numbers
    were read, changes from one call to the next."""
    meta = [{**line, "value": "time"} for line in model["meta"][:1]] + model["meta"][1:]
    return b"%PDF " + json.dumps({**model, "meta": meta}, ensure_ascii=False).encode()


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    """The sweep starts processes of its own, so with several test workers one of them takes the whole folder."""
    for item in items:
        if item.path.parent.name == "canary":
            item.add_marker(pytest.mark.xdist_group("canary"))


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
        patch.setattr(files, "S3Storage", Storage())
        # The sweep takes longer than a comment can be changed, and would find that the last answers are not the first.
        patch.setattr(comments, "CHANGEABLE", timedelta(days=1))
        original = connection.settings_dict["NAME"]
        marked = f"{original}_canary"
        copy_database(original, marked)
        patch.setitem(connection.settings_dict, "NAME", marked)
        try:
            with transaction.atomic():
                content = build_canary()
            yield content
        finally:  # Also when it could not be made, or the tests after it would go on in this database.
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
def sweep_workers(clients, calls, canary):
    with sweeper(clients, calls, canary) as workers:
        yield workers


@pytest.fixture(scope="package")
def ask_all(sweep_workers):
    return sweep_workers[0]


@pytest.fixture(scope="package")
def per_person(sweep_workers):
    return sweep_workers[1]


@pytest.fixture(scope="package")
def answers(ask_all):
    """What every kind of person gets from every call."""
    return ask_all()


@pytest.fixture(scope="package")
def assistant_answers(per_person):
    from projectzero.tests.canary.assistant_checks import capture

    return per_person(capture)
