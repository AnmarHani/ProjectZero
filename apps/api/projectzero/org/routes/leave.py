# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.leave import AwayView, MyLeaveView, PersonLeaveView

pz_urlpatterns = [
    pz_path("me/leave/", MyLeaveView.as_view(), "my-leave"),
    pz_path("people/away/", AwayView.as_view(), "people-away"),
    pz_path("people/<uuid:user_id>/leave/", PersonLeaveView.as_view(), "person-leave"),
]
