# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.req.views.ratings import RatingView

pz_urlpatterns = [
    pz_path("requests/<uuid:request_id>/rating/", RatingView.as_view(), "request-rating"),
]
