# SPDX-License-Identifier: AGPL-3.0-only

"""Nothing in the product reports to anybody how it is used, and nothing in it can call a server of Plane."""

import os
import re
import tomllib
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.db import connection

from plane.celery import app
from projectzero.proj.template_models import Template
from plane.db.models import Issue, IssueDescriptionVersion, Project

pytestmark = [pytest.mark.unit, pytest.mark.feature("privacy")]

own_samples = import_module("projectzero.core.migrations.0011_own_samples")
REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).parents[5])
# What a program could open. Texts, examples in input fields and the notice of the licence may name Plane.
SERVERS = re.compile(
    r"(?:telemetry|metrics|api|app|cdn|sites|media\.docs|smtp|analytics|posthog|sentry)\.plane\.(?:so|town)"
    r"|plane-marketing|cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare|fonts\.(?:googleapis|gstatic)\.com"
)
TRACKERS = re.compile(
    r"(?i)(?:^|[^a-z])(posthog|sentry[-_]sdk|@sentry/|opentelemetry|otlp|scout[-_]apm|mixpanel|amplitude-js|hotjar"
    r"|googletagmanager|clarity\.ms|datadog|newrelic|bugsnag|logrocket|fullstory|sendbeacon)"
)
SOURCES = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".html", ".sh", ".yml", ".yaml", ".toml", ".example"}
SKIPPED = {"node_modules", "build", "dist", "tests", "__tests__", "migrations", "locales", "public", ".venv", "tmp"}


def shipped():
    for top in ("apps", "packages", "deployments"):
        for folder, names, files in os.walk(REPO / top):
            names[:] = [name for name in names if name not in SKIPPED and not name.startswith(".")]
            for name in files:
                path = Path(folder, name)
                if (path.suffix in SOURCES or "Dockerfile" in name or name == "package.json") and ".test." not in name:
                    yield path


def found(pattern, paths):
    return [
        f"{path.relative_to(REPO)}:{number}: {match[0].strip()}"
        for path in paths
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1)
        # The proxies are Go programs of others. Their version pins name a library that reports nowhere by itself.
        for match in pattern.finditer(line)
        if "go.opentelemetry.io" not in line
    ]


def test_no_code_names_a_server_of_plane():
    paths = [*shipped(), *REPO.glob("docker-compose*.yml"), REPO / "setup.sh"]
    assert len(paths) > 1000
    assert found(SERVERS, paths) == []


def test_the_samples_of_a_new_organization_load_nothing_from_elsewhere():
    samples = [
        *(REPO / "apps/api/plane/seeds").rglob("*.json"),
        *(REPO / "apps/api/projectzero").rglob("samples/*.json"),
    ]
    assert len(samples) > 5
    assert found(re.compile(r"https?://(?!www\.w3\.org/)[^\s\"'<\\\\]+"), samples) == []


@pytest.mark.django_db
def test_old_samples_and_their_copies_lose_the_pictures(workspace):
    project = Project.objects.create(
        name="Start", identifier="STA", workspace=workspace, network=0, cover_image=f"{own_samples.COVER}?w=870"
    )
    text = '<p>One</p>{}<p>Two</p><image-component src="8c1b7f3e"></image-component>'
    old = '<image-component src="https://media.docs.plane.so/seed_assets/21.png" width="395px"></image-component>'
    own = {"type": "imageComponent", "attrs": {"src": "8c1b7f3e"}}
    node = {"type": "imageComponent", "attrs": {"src": "https://media.docs.plane.so/seed_assets/21.png"}}
    item = Issue.objects.create(
        name="Try it",
        project=project,
        description_html=text.format(old),
        description_json={"type": "doc", "content": [node, own]},
    )
    version = IssueDescriptionVersion.objects.create(
        issue=item, project=project, workspace=workspace, owned_by=workspace.owner, description_html=text.format(old)
    )
    template = Template.objects.create(name_en="Start", draft={"items": [{"description_html": text.format(old)}]})
    own_samples.forwards(apps, SimpleNamespace(connection=connection))
    for row in (project, item, version, template):
        row.refresh_from_db()
    assert project.cover_image == ""
    assert item.description_html == version.description_html == text.format("")
    assert item.description_json == {"type": "doc", "content": [own]}
    assert template.draft == {"items": [{"description_html": text.format("")}]}


def test_no_email_loads_anything():
    emails = [
        *(REPO / "apps/api/templates").rglob("*.html"),
        *(REPO / "apps/api/projectzero/templates").rglob("*.html"),
    ]
    assert len(emails) > 20
    assert found(re.compile(r"""(?i)<(?:img|link|script|iframe)\b[^>]*https?://|url\(['"]?https?://"""), emails) == []


def test_no_tracker_is_used_or_installed():
    assert found(TRACKERS, shipped()) == []
    needs = tomllib.loads((REPO / "apps/api/pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    assert [need for need in needs if TRACKERS.search(need)] == []


def test_no_job_reports_anything():
    names = [*app.conf.beat_schedule, *(entry["task"] for entry in app.conf.beat_schedule.values()), *app.tasks]
    assert [name for name in names if re.search("metric|telemetry|report_usage", name)] == []
