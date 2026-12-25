# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.deactivate import DeactivateView, ReactivateView

pz_urlpatterns = [
    pz_path("people/<uuid:user_id>/deactivate/", DeactivateView.as_view(), "person-deactivate"),
    pz_path("people/<uuid:user_id>/reactivate/", ReactivateView.as_view(), "person-reactivate"),
]
