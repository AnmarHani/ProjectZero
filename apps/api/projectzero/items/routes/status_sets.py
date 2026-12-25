# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from projectzero.core.routing import pz_path
from projectzero.items.views import status_sets as views

SET = "status-sets/<uuid:set_id>/"
PROJECT = "projects/<uuid:project_id>/status-set/"

pz_urlpatterns = [
    pz_path("status-sets/", views.Collections.as_view(), "status-sets"),
    pz_path(SET, views.Collection.as_view(), "status-set"),
    pz_path(SET + "statuses/", views.Statuses.as_view(), "statuses"),
    pz_path(SET + "statuses/<uuid:status_id>/", views.OneStatus.as_view(), "status"),
    pz_path(SET + "order/", views.Reorder.as_view(), "status-order"),
    pz_path(PROJECT, views.UseSet.as_view(), "project-status-set"),
    pz_path(PROJECT + "preview/", views.Preview.as_view(), "project-status-preview"),
]
