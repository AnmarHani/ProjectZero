# SPDX-License-Identifier: AGPL-3.0-only

"""A draft belongs to who wrote it."""

from types import SimpleNamespace

import pytest
from django.test import Client

from projectzero.tests.give import give
from plane.app.views.workspace.draft import WorkspaceDraftIssueViewSet
from plane.db.models import DraftIssue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


def test_only_its_author_deletes_a_draft(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    sara, omar = make_user("sara@example.com"), make_user("omar@example.com")
    for person in (sara, omar):
        give(person, "manager", {"project": project.id})
    draft = DraftIssue.objects.create(name="Offer", workspace=workspace, project=project)
    DraftIssue.objects.filter(id=draft.id).update(created_by=sara)

    def delete(person):
        client = Client(raise_request_exception=False)
        client.force_login(person)
        return client.delete(f"/api/workspaces/northwind/draft-issues/{draft.id}/").status_code

    assert delete(omar) in (403, 404)
    # The database lets nobody have the role that Plane's check of roles lets pass, so the view is asked without it.
    with pytest.raises(DraftIssue.DoesNotExist):
        WorkspaceDraftIssueViewSet.destroy.__wrapped__(None, SimpleNamespace(user=omar), "northwind", draft.id)
    assert DraftIssue.objects.filter(id=draft.id).exists()
    assert delete(sara) == 204
    assert not DraftIssue.objects.filter(id=draft.id).exists()
