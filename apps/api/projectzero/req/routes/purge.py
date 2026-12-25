# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.purge import AskToDeleteView, DeletionView, PurgeAgreementView, PurgeView

pz_urlpatterns = [
    pz_path("requests/<str:ref>/ask-to-delete/", AskToDeleteView.as_view(), "request-ask-to-delete"),
    pz_path("requests/<uuid:request_id>/deletion/", DeletionView.as_view(), "request-deletion"),
    pz_path("departments/<uuid:department_id>/purge/", PurgeView.as_view(), "department-purge"),
    pz_path("departments/<uuid:department_id>/purge/agree/", PurgeAgreementView.as_view(), "department-purge-agree"),
]
