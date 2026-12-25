# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from projectzero.core.routing import pz_path
from projectzero.org.views.docs import DocSharingView, DocsView

pz_urlpatterns = [
    pz_path("docs/", DocsView.as_view(), "docs"),
    pz_path("docs/<uuid:page_id>/sharing/", DocSharingView.as_view(), "doc-sharing"),
]
