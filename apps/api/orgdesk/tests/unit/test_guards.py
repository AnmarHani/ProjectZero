# SPDX-License-Identifier: AGPL-3.0-only

from importlib import import_module

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction

from plane.db.models import APIToken, DeployBoard, Project, Webhook

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-04.13")]

migration = import_module("orgdesk.org.migrations.0001_guards_g2_g4")


def run(step):
    with connection.schema_editor() as editor:
        step(apps, editor)


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


def test_a_project_cannot_be_made_public(project):
    with pytest.raises(IntegrityError, match="od_g2_secret"), transaction.atomic():
        Project.objects.filter(pk=project.pk).update(network=2)


def test_a_project_cannot_be_published(project):
    with pytest.raises(IntegrityError, match="Guard G4"), transaction.atomic():
        DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)


def test_an_existing_database_is_made_to_fit_and_then_guarded(workspace):
    run(migration.remove_guards)
    for deleted_at in (None, "2026-01-01T00:00:00Z"):
        name = f"p-{deleted_at}"
        project = Project.objects.create(
            name=name, identifier=name[:12], workspace=workspace, network=2, deleted_at=deleted_at
        )
        DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)
    Webhook.objects.create(workspace=workspace, url="https://hook.example.com")
    APIToken.objects.create(user=workspace.owner, workspace=workspace)

    run(migration.make_data_fit)
    run(migration.add_guards)

    projects = Project._base_manager.values_list("network", "guest_view_all_features")
    assert list(projects) == [(0, True), (0, True)]
    assert not DeployBoard._base_manager.exists()
    assert [Webhook.objects.get().is_active, APIToken.objects.get().is_active] == [False, False]
    test_a_project_cannot_be_made_public(Project.objects.get())


def test_the_guards_can_be_removed(project):
    run(migration.remove_guards)
    Project.objects.filter(pk=project.pk).update(network=2)
    DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)
