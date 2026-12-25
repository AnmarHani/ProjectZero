# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""The reader's directory of project and list documents."""

from django.db import transaction
from django.db.models import Case, Exists, OuterRef, Prefetch, Q, When
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.views import PzAPIView, page_size
from projectzero.org import audience, changes, doc_access
from projectzero.org.models import Department, DocShare, Team
from projectzero.org.views.grants import Entry
from plane.db.models import Page, ProjectPage, UserFavorite

PAGE_SIZE = 50


class DocsQuery(serializers.Serializer):
    tab = serializers.ChoiceField(["all", "mine", "shared", "favorites"], default="all")
    project = serializers.UUIDField(required=False)
    q = serializers.CharField(allow_blank=True, max_length=500, default="")
    page = serializers.IntegerField(min_value=1, max_value=10**9, default=1)


def _documents(user_id, tab, q, project=None):
    if project and not doc_access.links_for(user_id, project).exists():
        raise NotFound()
    links = doc_access.visible_links(user_id, project).filter(page__parent=None, page__archived_at=None)
    if q:
        links = links.filter(page__name__icontains=q)
    if tab == "mine":
        links = links.filter(page__owned_by_id=user_id)
    elif tab == "shared":
        links = links.exclude(page__owned_by_id=user_id)

    # A page linked to several projects needs one stable, permitted destination before counting or paging.
    preferred = doc_access.preferred_links(user_id, links)
    destinations = preferred.order_by("page_id", "-can_write", "project_id").distinct("page_id").values("id")
    favorites = UserFavorite.objects.filter(
        user_id=user_id,
        workspace_id=OuterRef("workspace_id"),
        entity_type="page",
        entity_identifier=OuterRef("page_id"),
    )
    docs = ProjectPage.objects.filter(id__in=destinations).annotate(
        is_favorite=Exists(favorites),
        has_audience=Exists(DocShare.objects.filter(page_id=OuterRef("page_id"))),
        owner_label=Case(
            When(
                Q(page__owned_by__is_active=True, page__owned_by__is_bot=False)
                | Q(page__owned_by__pz_service_account__isnull=False),
                then="page__owned_by__display_name",
            )
        ),
    )
    if tab == "favorites":
        docs = docs.filter(is_favorite=True)
    return (
        docs.order_by("-page__updated_at", "page_id")
        .only(
            "page__name",
            "page__access",
            "page__updated_at",
            "page__owned_by_id",
            "project__identifier",
            "project__name",
        )
        .select_related("page", "project")
    )


class DocsView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        query = DocsQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        page = params.pop("page")
        docs = _documents(request.user.id, **params)
        total = docs.count()
        size = page_size(request, PAGE_SIZE)
        start = (page - 1) * size
        rows = [
            {
                "id": link.page_id,
                "name": link.page.name,
                "owner_label": link.owner_label or None,
                "updated_at": link.page.updated_at,
                "is_private": link.page.access == Page.PRIVATE_ACCESS and not link.has_audience,
                "has_audience": link.has_audience,
                "is_favorite": link.is_favorite,
                "is_mine": link.page.owned_by_id == request.user.id,
                "project": {"id": link.project_id, "identifier": link.project.identifier, "label": link.project.name},
            }
            for link in docs[start : start + size]
        ]
        return Response({"results": rows, "total": total, "next_page": page + 1 if total > start + size else None})


class DocSharing(serializers.Serializer):
    sharing = serializers.ChoiceField(["private", "project", "audience"])
    audience = Entry(many=True, max_length=200, default=list)

    def validate(self, data):
        entries = data["audience"]
        if (data["sharing"] == "audience") != bool(entries) or any(
            row["kind"] == audience.Kind.EVERYONE for row in entries
        ):
            raise serializers.ValidationError("invalid_audience")
        return data


class DocSharingView(PzAPIView):
    access_rule = "signed_in"

    def _one(self, request, page_id, *, lock=False):
        project = request.query_params.get("project")
        if project:
            try:
                project = serializers.UUIDField().run_validation(project)
            except serializers.ValidationError:
                raise NotFound() from None
        user = request.user
        links = doc_access.visible_links(user.id, project).filter(page_id=page_id)
        query = Page.objects.filter(id__in=links.values("page_id"))
        if lock:
            query = query.select_for_update()
        page = query.first()
        if not page:
            raise NotFound()
        editable = doc_access.visible_links(user.id, project, write=True).filter(page_id=page_id).exists()
        return page, editable

    def _describe(self, page, user, editable):
        share = getattr(page, "pz_share", None)
        owner = page.owned_by_id == user.id
        entries = []
        if owner and share:
            locale = i18n.locale_of(user)
            rows = share.audience.entries.select_related("user").prefetch_related(
                Prefetch("team", Team.objects.labelled(locale)),
                Prefetch("department", Department.objects.labelled(locale)),
            )
            entries = Entry(rows, many=True).data
        mode = "audience" if share else "project" if page.access == Page.PUBLIC_ACCESS else "private"
        return Response(
            {"sharing": mode, "audience": entries, "can_share": owner and editable and not page.archived_at}
        )

    def get(self, request, page_id):
        page, editable = self._one(request, page_id)
        return self._describe(page, request.user, editable)

    @transaction.atomic
    def put(self, request, page_id):
        with changes.change(request.user):
            page, editable = self._one(request, page_id, lock=True)
            if page.owned_by_id != request.user.id or not editable or page.archived_at:
                raise Refused()
            form = DocSharing(data=request.data)
            if not form.is_valid():
                raise Invalid("invalid_audience", message_key="docs.invalid_audience")
            data = form.validated_data
            page.access = Page.PUBLIC_ACCESS if data["sharing"] == "project" else Page.PRIVATE_ACCESS
            page.save(update_fields=["access", "updated_at"])
            if data["sharing"] == "audience":
                DocShare.objects.update_or_create(page=page, defaults={"audience": audience.make(data["audience"])})
            else:
                doc_access.clear_share(page.id)
            page.refresh_from_db()
            return self._describe(page, request.user, editable)
