# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.items.views.personal_calendly import PersonalCalendlyView, PersonalReadNowView

pz_urlpatterns = [
    pz_path("meetings/calendly/", PersonalCalendlyView.as_view(), "personal-calendly"),
    pz_path("meetings/calendly/read-now/", PersonalReadNowView.as_view(), "personal-calendly-read-now"),
]
