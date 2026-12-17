# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core.i18n import current_locale
from orgdesk.core.permissions import DEPARTMENT, ORG_ACCESS_MANAGE, PROJECT
from orgdesk.core.views import OdAPIView
from orgdesk.org.access import places
from orgdesk.org.models import Department


class PlacesView(OdAPIView):
    """The name of every department and project, and nothing else about them.

    For the "Roles and access" page: without the name of a project nobody could give it a new manager after its last
    one has left.
    """

    access_rule = ORG_ACCESS_MANAGE

    def get(self, request):
        departments = Department.objects.labelled(current_locale()).values_list("id", "label")
        projects = places.projects().order_by("name").values_list("id", "name")
        rows = [(DEPARTMENT, *row) for row in departments] + [(PROJECT, *row) for row in projects]
        return Response({"results": [{"kind": kind, "id": id, "label": label} for kind, id, label in rows]})
