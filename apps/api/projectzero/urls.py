# SPDX-License-Identifier: AGPL-3.0-only

from django.urls import include, path

from projectzero.core.routing import PZ_PREFIX, collect
from projectzero.settings import APPS
from plane.urls import handler404  # noqa: F401  (Django reads it from the root URL file)

PACKAGES = [f"projectzero.{app}" for app in APPS]

# Django takes the first match, so a Plane address listed by us is answered by us.
urlpatterns = [
    path(PZ_PREFIX, include(collect("pz_urlpatterns", PACKAGES))),
    *collect("plane_urlpatterns", PACKAGES),
    path("", include("plane.urls")),
]
