# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.forms.views_import import (
    FormGoogleView,
    GoogleImportView,
    GoogleLookView,
    GoogleView,
    SheetImportView,
    SheetLookView,
)

pz_urlpatterns = [
    pz_path("forms/import/", SheetImportView.as_view(), "form-import"),
    pz_path("forms/import/look/", SheetLookView.as_view(), "form-import-look", returns_data=False),
    pz_path("forms/google/", GoogleView.as_view(), "form-google", returns_data=False),
    pz_path("forms/google/look/", GoogleLookView.as_view(), "form-google-look", returns_data=False),
    pz_path("forms/google/import/", GoogleImportView.as_view(), "form-google-import"),
    pz_path("forms/<uuid:form_id>/google/", FormGoogleView.as_view(), "form-google-source"),
]
