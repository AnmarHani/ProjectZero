# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The same accessible Views as the project and cross-project lists, without filter details or recipients."""

from django.db.models import Exists, OuterRef, Q
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.core.views import PzAPIView, page_size
from projectzero.items import second_names, view_sharing
from projectzero.items.second_name_models import SecondName
from projectzero.org import access
from projectzero.org.access import places
from plane.db.models import IssueView, UserFavorite

PAGE_SIZE = 50


class DirectoryQuery(serializers.Serializer):
    tab = serializers.ChoiceField(("all", "mine", "shared", "favorites"), default="all")
    project = serializers.UUIDField(required=False)
    workspace = serializers.SlugField(required=False, max_length=255)
    q = serializers.CharField(allow_blank=True, max_length=500, default="")
    page = serializers.IntegerField(min_value=1, max_value=10**9, default=1)


class ViewDirectory(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        form = DirectoryQuery(data=request.query_params)
        form.is_valid(raise_exception=True)
        values, person = form.validated_data, request.user.id
        tab, project, q = values["tab"], values.get("project"), values["q"]
        favorites = UserFavorite.objects.filter(
            user_id=person, entity_type="view", entity_identifier=OuterRef("id"), workspace_id=OuterRef("workspace_id")
        )
        views = IssueView.objects.filter(view_sharing.visible_to(person)).annotate(is_favorite=Exists(favorites))
        if slug := values.get("workspace"):
            views = views.filter(workspace__slug=slug)
        if q:
            arabic = SecondName.objects.filter(kind="view", name_ar__icontains=q).values("thing_id")
            views = views.filter(Q(name__icontains=q) | Q(pk__in=arabic))
        if tab == "mine":
            views = views.filter(owned_by_id=person)
        elif tab == "shared":
            views = views.exclude(owned_by_id=person)
        elif tab == "favorites":
            views = views.filter(is_favorite=True)
        readable = [scope[PROJECT] for scope in access.places_with(person, PROJECT_READ)]
        projects = dict(places.projects().filter(pk__in=readable, archived_at=None).values_list("id", "name"))
        views = views.filter(Q(project_id=None) | Q(project_id__in=projects.keys())).order_by("-updated_at", "pk")
        size = page_size(request, PAGE_SIZE)
        start = (values["page"] - 1) * size
        if project:
            # A multi-project View matches its positive saved selections, never a project the reader cannot see.
            ids = []
            if project in projects:
                possible = views.filter(Q(project_id=None) | Q(project_id=project)).only(
                    "project_id", "filters", "rich_filters"
                )
                ids = [row.pk for row in possible.iterator() if project in view_sharing.selected_projects(row)]
            views = views.filter(pk__in=ids)
        rows = list(
            views.only("name", "project_id", "owned_by_id", "display_filters", "filters", "rich_filters")[
                start : start + size + 1
            ]
        )
        names = second_names.read("view", [row.pk for row in rows])
        results = []
        for row in rows[:size]:
            selected = projects.keys() & view_sharing.selected_projects(row)
            display = row.display_filters if isinstance(row.display_filters, dict) else {}
            layout = display.get("layout")
            if layout not in ("list", "kanban", "calendar", "spreadsheet", "gantt_chart"):
                layout = "list" if row.project_id else "spreadsheet"
            results.append(
                {
                    "id": row.pk,
                    "name": row.name,
                    "name_ar": names.get(row.pk, ""),
                    "is_mine": row.owned_by_id == person,
                    "project_id": row.project_id,
                    "is_favorite": row.is_favorite,
                    "layout": layout,
                    "projects": [
                        {"id": pk, "label": projects[pk]}
                        for pk in sorted(selected, key=lambda pk: (projects[pk].casefold(), pk))
                    ],
                }
            )
        return Response({"results": results, "next_page": values["page"] + 1 if len(rows) > size else None})
