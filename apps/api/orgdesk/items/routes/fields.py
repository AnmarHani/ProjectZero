# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.fields import FieldsView, FieldView, RestoreFieldView

od_urlpatterns = [
    od_path("fields/", FieldsView.as_view(), "fields"),
    od_path("fields/<uuid:field_id>/", FieldView.as_view(), "field"),
    od_path("fields/<uuid:field_id>/restore/", RestoreFieldView.as_view(), "field-restore"),
]
