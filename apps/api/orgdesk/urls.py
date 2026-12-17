# SPDX-License-Identifier: AGPL-3.0-only

from django.urls import include, path

from orgdesk.core.routing import OD_PREFIX, collect
from orgdesk.settings import APPS
from plane.urls import handler404  # noqa: F401  (Django reads it from the root URL file)

PACKAGES = [f"orgdesk.{app}" for app in APPS]

# Django takes the first match, so a Plane address listed by us is answered by us.
urlpatterns = [
    path(OD_PREFIX, include(collect("od_urlpatterns", PACKAGES))),
    *collect("plane_urlpatterns", PACKAGES),
    path("", include("plane.urls")),
]
