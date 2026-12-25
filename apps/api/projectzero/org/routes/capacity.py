# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.capacity import CapacityView

pz_urlpatterns = [pz_path("people/<uuid:user_id>/hours/", CapacityView.as_view(), "person-hours")]
