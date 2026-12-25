# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from projectzero.core.routing import pz_path
from projectzero.items.views.labels import SharedLabel, SharedLabels

pz_urlpatterns = [
    pz_path("labels/", SharedLabels.as_view(), "shared-labels"),
    pz_path("labels/<uuid:label_id>/", SharedLabel.as_view(), "shared-label"),
]
