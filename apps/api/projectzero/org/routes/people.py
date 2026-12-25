# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.people import PersonView

pz_urlpatterns = [pz_path("people/<uuid:user_id>/", PersonView.as_view(), "person")]
