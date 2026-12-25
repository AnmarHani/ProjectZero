# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.contrib.postgres.expressions import ArraySubquery
from django.db.models import Exists, F, OuterRef, Q, Subquery

from projectzero.core import by_token, hooks, i18n
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.org import access, audience, service_accounts
from projectzero.org.access import places, usage
from projectzero.org.gate.project import WRITE_LEVEL
from projectzero.org.models import DocShare
from plane.app.permissions import ROLE
from plane.db.models import Page, ProjectMember, ProjectPage


def links_for(user_id, project_id=None, *, write=False):
    """A page is read through a current project link. A selected audience never grants a write."""
    readable = {
        pk: rights.tier
        for (kind, pk), rights in access.held(user_id).items()
        if kind == PROJECT and PROJECT_READ in rights.permissions
    }
    memberships = ProjectMember.objects.filter(
        project_id__in=readable,
        project__in=places.projects().filter(archived_at=None, page_view=True),
        workspace_id=F("project__workspace_id"),
        member_id=user_id,
        is_active=True,
    )
    if project_id:
        memberships = memberships.filter(project_id=project_id)
    if write:
        memberships = memberships.filter(
            role__gte=WRITE_LEVEL, project_id__in=[pk for pk, tier in readable.items() if tier >= WRITE_LEVEL]
        )
    return memberships


def visible_links(user_id, project_id=None, write=False):
    memberships = links_for(user_id, project_id, write=write)
    others = Q(page__access=Page.PUBLIC_ACCESS, page__pz_share=None)
    if not write:
        members = [
            pk
            for (kind, pk), rights in access.held(user_id).items()
            if kind == PROJECT and rights.tier > ROLE.GUEST.value
        ]
        full = memberships.filter(role__gt=ROLE.GUEST.value, project_id__in=members)
        others |= Q(page__pz_share__audience_id__in=audience.audiences_of(user_id))
        others &= Q(project__guest_view_all_features=True) | Q(project_id__in=full.values("project_id"))
    return ProjectPage.objects.filter(
        Q(page__owned_by_id=user_id) | others,
        project_id__in=memberships.values("project_id"),
        workspace_id=F("project__workspace_id"),
        page__workspace_id=F("workspace_id"),
        page__deleted_at=None,
    )


@service_accounts.register_owned("docs")
def _own(account_id):
    """Only what the others in the project do not read anyway."""
    return Page.objects.filter(owned_by=account_id).exclude(access=Page.PUBLIC_ACCESS, pz_share=None).exists()


def preferred_links(user_id, links):
    read_only = [
        pk for (kind, pk), rights in access.held(user_id).items() if kind == PROJECT and rights.tier < WRITE_LEVEL
    ]
    writable = ProjectMember.objects.filter(
        project_id=OuterRef("project_id"), member_id=user_id, is_active=True, role__gte=WRITE_LEVEL
    ).exclude(project_id__in=read_only)
    return links.annotate(can_write=Exists(writable)).order_by("-can_write", "project_id")


def search_pages(user_id, slug, query, project_id=None, mentions=False):
    if not by_token.allows("docs"):
        # An access token for work items may search, and finds everything else there is to find.
        return Page.objects.none()
    permitted = visible_links(user_id, project_id).filter(workspace__slug=slug, page__archived_at=None)
    links = preferred_links(user_id, permitted.filter(page_id=OuterRef("id")))
    pages = Page.objects.filter(id__in=permitted.values("page_id"), name__icontains=query or "")
    if mentions:
        return (
            pages.annotate(doc_project=Subquery(links.values("project_id")[:1]))
            .order_by("-created_at", "id")
            .values("name", "id", "logo_props", "workspace__slug", **{"projects__id": F("doc_project")})
        )
    return (
        pages.annotate(
            project_ids=ArraySubquery(links.values("project_id")),
            project_identifiers=ArraySubquery(links.values("project__identifier")),
        )
        .order_by("-created_at", "id")
        .values("name", "id", "project_ids", "project_identifiers", "workspace__slug")
    )


def visible_favorites(user_id):
    links = visible_links(user_id).filter(page_id=OuterRef("entity_identifier"), project_id=OuterRef("project_id"))
    return ~Q(entity_type="page") | Q(Exists(links))


def visible_recents(user_id):
    links = visible_links(user_id).filter(page_id=OuterRef("entity_identifier"), project_id=OuterRef("project_id"))
    return ~Q(entity_name="page") | Q(Exists(links))


def clear_share(page_id):
    DocShare.objects.filter(page_id=page_id).delete()


@usage.register_source
def _team_usage(team):
    if DocShare.objects.filter(page__deleted_at=None, audience__entries__team=team).exists():
        yield {"kind": "doc", "place": {"organization": True}, "role": i18n.t("docs.shared_doc")}


def register():
    hooks.register("doc_links", visible_links)
    hooks.register("doc_search", search_pages)
    hooks.register("visible_doc_favorites", visible_favorites)
    hooks.register("visible_doc_recents", visible_recents)
    hooks.register("clear_doc_share", clear_share)
