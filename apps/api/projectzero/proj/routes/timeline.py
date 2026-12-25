# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.proj.timeline_views import TimelineView

pz_urlpatterns = [pz_path("timeline/", TimelineView.as_view(), "timeline")]
