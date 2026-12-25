# SPDX-License-Identifier: AGPL-3.0-only

"""Unit tests for `projectzero.org.access.scoped` and the static isolation guard on `projectzero.ins`."""

import inspect
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils import timezone

from projectzero.ins import cards, compile, sources, spec
from projectzero.org import access, changes
from projectzero.org.access import scoped
from projectzero.org.access.scoped import Scoped
from projectzero.org.models import Department, ItemAccess
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("dashboards", "security")]

INS_DIR = Path(__file__).resolve().parents[2] / "ins"
FORBIDDEN = ("Issue.objects", "Issue.issue_objects", "Issue.all_objects", "Request.objects", "Value.objects")


def test_scoped_cannot_be_constructed_outside_org_access():
    with pytest.raises(TypeError):
        Scoped(Issue.objects.none(), None, "work_items")
    with pytest.raises(TypeError):
        Scoped(Issue.objects.none(), None, "work_items", _token=object())


def test_compute_and_compile_refuse_a_plain_queryset():
    params = inspect.signature(cards.compute).parameters
    assert "queryset" not in params
    assert "rows" not in params
    with pytest.raises(TypeError):
        compile.apply_filters(Issue.objects.none(), sources.get("work_items"), [])
    with pytest.raises(TypeError):
        compile.execute(Issue.objects.none(), None, [], scope_notice=True)


def test_no_card_module_under_ins_names_raw_item_or_value_managers():
    """`overview.py` is the org-admin whole-organization overview; no other file under `ins/` may touch
    raw Issue, Request or Value managers."""
    offenders = []
    for path in sorted(INS_DIR.rglob("*.py")):
        if path.name == "overview.py" or "migrations" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for forbidden in FORBIDDEN:
            if forbidden in text:
                offenders.append(f"{path.relative_to(INS_DIR)}: {forbidden}")
    assert offenders == []


def test_work_items_source_matches_spec_keys():
    source = sources.get("work_items")
    assert source is not None
    assert set(source.groups) == spec.GROUPS["work_items"]
    assert set(source.dates) == spec.DATES["work_items"]
    assert set(source.measures) == spec.MEASURES["work_items"]


def test_scoped_work_items_filters_by_project_read_and_excludes_special_rows(workspace, make_user):
    sara = make_user("sara@example.com")
    outsider = make_user("outsider@example.com")
    proj_a = Project.objects.create(name="Alpha", identifier="ALP", workspace=workspace, network=0)
    proj_b = Project.objects.create(name="Beta", identifier="BET", workspace=workspace, network=0)
    archived_proj = Project.objects.create(
        name="Old", identifier="OLD", workspace=workspace, network=0, archived_at=timezone.now()
    )
    queue_proj = Project.objects.create(name="IT Queue", identifier="ITQ", workspace=workspace, network=0)
    with changes.automatic():
        Department.objects.create(name_en="IT", code="IT", queue_project=queue_proj)

    for project in (proj_a, proj_b, archived_proj, queue_proj):
        State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    triage = State.objects.create(name="Triage", project=proj_a, group="triage", is_triage=True, color="#111")

    give(sara, "editor", {"project": proj_a.id})
    give(sara, "editor", {"project": archived_proj.id})
    give(sara, ["org.emergency.use"], ORG)

    normal = Issue.objects.create(name="Normal", project=proj_a)
    Issue.objects.create(name="Draft", project=proj_a, is_draft=True)
    Issue.objects.create(name="Archived", project=proj_a, archived_at=timezone.now().date())
    deleted = Issue.objects.create(name="Deleted", project=proj_a)
    deleted.delete()
    Issue.objects.create(name="Triage item", project=proj_a, state=triage)
    Issue.objects.create(name="In archived project", project=archived_proj)
    Issue.objects.create(name="In queue", project=queue_proj)

    secret = Issue.objects.create(name="Secret", project=proj_b)
    # Emergency access grants single-item access, which must NOT appear in dashboard scoped querysets.
    with changes.automatic():
        ItemAccess.objects.create(
            user=sara, issue=secret, reason="Urgent check", expires_at=timezone.now() + timedelta(hours=1)
        )

    wrapped = access.scoped.work_items(sara.id)
    assert isinstance(wrapped, Scoped)
    assert (wrapped.viewer_id, wrapped.source) == (sara.id, "work_items")
    assert list(wrapped.queryset.values_list("id", flat=True)) == [normal.id]
    assert list(access.scoped.of("work_items", sara.id).queryset.values_list("id", flat=True)) == [normal.id]
    assert list(access.scoped.work_items(outsider.id).queryset) == []


def test_register_source_wraps_custom_source_queryset(monkeypatch):
    monkeypatch.setattr(scoped, "_sources", dict(scoped._sources))
    scoped.register_source("custom_test", lambda _uid: Issue.objects.none())
    wrapped = scoped.of("custom_test", "user-1")
    assert isinstance(wrapped, Scoped)
    assert (wrapped.source, wrapped.viewer_id) == ("custom_test", "user-1")
    with pytest.raises(KeyError):
        scoped.of("nonexistent_source", "user-1")
