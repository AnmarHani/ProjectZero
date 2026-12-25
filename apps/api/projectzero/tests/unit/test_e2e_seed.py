# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from types import SimpleNamespace

import pytest
from django.core.management import CommandError, call_command

from projectzero.org.management.commands import pz_e2e_seed

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("enabled", "host", "database"),
    [("0", "e2e-db", "projectzero_e2e"), ("1", "localhost", "projectzero_e2e"), ("1", "e2e-db", "plane")],
)
def test_seed_refuses_other_databases_even_in_debug(monkeypatch, settings, enabled, host, database):
    settings.DEBUG = True
    monkeypatch.setenv("PZ_E2E", enabled)
    db = SimpleNamespace(settings_dict={"HOST": host, "NAME": database})
    monkeypatch.setattr(pz_e2e_seed, "connection", db)
    with pytest.raises(CommandError, match="disposable"):
        call_command("pz_e2e_seed")


@pytest.mark.parametrize(
    ("enabled", "host", "database"),
    [("0", "e2e-db", "projectzero_e2e"), ("1", "localhost", "projectzero_e2e"), ("1", "e2e-db", "plane")],
)
def test_worker_refuses_non_browser_databases(monkeypatch, enabled, host, database):
    from projectzero.tests import e2e_worker

    monkeypatch.setenv("PZ_E2E", enabled)
    db = SimpleNamespace(settings_dict={"HOST": host, "NAME": database})
    monkeypatch.setattr(e2e_worker, "connection", db)
    with pytest.raises(CommandError, match="disposable"):
        e2e_worker.run(once=True)


@pytest.mark.django_db
def test_worker_claims_only_templates_and_imports(monkeypatch, settings):
    from projectzero.core import jobs
    from projectzero.tests import e2e_worker

    monkeypatch.setenv("PZ_E2E", "1")
    db = SimpleNamespace(settings_dict={"HOST": "e2e-db", "NAME": "projectzero_e2e"})
    monkeypatch.setattr(e2e_worker, "connection", db)
    calls = []

    def batch(kinds, count):
        assert settings.EMAIL_BACKEND == "django.core.mail.backends.locmem.EmailBackend"
        calls.append((kinds, count))

    monkeypatch.setattr(jobs, "run_local_batch", batch)
    e2e_worker.run(once=True)
    assert calls == [(("templates.run", "items.import", "items.import_undo"), 1)]
