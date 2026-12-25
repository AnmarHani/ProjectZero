# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.org.views.ownership import TransferOwnerView

pz_urlpatterns = [pz_path("org/owner/transfer/", TransferOwnerView.as_view(), "owner-transfer")]
