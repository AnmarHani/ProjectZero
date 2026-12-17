# SPDX-License-Identifier: AGPL-3.0-only

from django.contrib.postgres.aggregates import ArrayAgg
from django.db.models import Q
from rest_framework.response import Response

from orgdesk.core import permissions as p
from orgdesk.core.errors import Refused
from orgdesk.core.i18n import current_locale
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, people
from orgdesk.org.audience import Kind
from orgdesk.org.models import Department, Group

# Who holds one of these anywhere puts people on lists.
DECIDES = (p.ORG_ACCESS_MANAGE, p.DEPT_ACCESS_GRANT, p.DEPT_TYPES_MANAGE, p.PROJECT_ACCESS_GRANT)


class AudienceOptionsView(OdAPIView):
    """Every group and department with the IDs of its members, for the field that people, groups and departments are
    chosen in. Whoever gives them something has to know who they are. People come from Plane's own member list."""

    access_rule = "custom"

    def get(self, request):
        if not any(access.places_with(request.user.id, permission) for permission in DECIDES):
            raise Refused()
        active = Q(members__user__in=people.active())
        return Response(
            {
                "results": [
                    {"kind": kind, "id": row.id, "label": row.label, "members": row.people}
                    for kind, model in ((Kind.GROUP, Group), (Kind.DEPARTMENT, Department))
                    for row in model.objects.labelled(current_locale()).annotate(
                        people=ArrayAgg("members__user", filter=active, default=[])
                    )
                ]
            }
        )
