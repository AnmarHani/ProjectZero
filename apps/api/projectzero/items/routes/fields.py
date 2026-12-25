# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.fields import FieldsView, FieldView, RestoreFieldView

pz_urlpatterns = [
    pz_path("fields/", FieldsView.as_view(), "fields"),
    pz_path("fields/<uuid:field_id>/", FieldView.as_view(), "field"),
    pz_path("fields/<uuid:field_id>/restore/", RestoreFieldView.as_view(), "field-restore"),
]
