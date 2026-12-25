# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.me import MeView

pz_urlpatterns = [pz_path("me/", MeView.as_view(), "me")]
