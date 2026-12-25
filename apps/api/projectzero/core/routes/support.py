# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.core.views_support import SupportView

pz_urlpatterns = [pz_path("support/", SupportView.as_view(), "support")]
