# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from rest_framework.response import Response

from orgdesk.core import permissions as p
from orgdesk.core.i18n import current_locale
from orgdesk.core.views import OdAPIView
from orgdesk.org import access
from orgdesk.org.models import Department
from orgdesk.org.views.departments import DepartmentName

# A page in the settings -> the permissions of which one is enough to see it.
SETTINGS_PAGES = {
    "departments": {p.ORG_GROUPS_MANAGE, p.ORG_DEPARTMENTS_MANAGE, p.DEPT_MEMBERS_MANAGE, p.DEPT_SETTINGS_MANAGE},
    "roles": {p.ORG_ROLES_MANAGE, p.ORG_ACCESS_MANAGE},
    "sign-in": {p.ORG_SIGNIN_MANAGE},
    "email": {p.ORG_EMAIL_MANAGE},
    "ai": {p.ORG_AI_MANAGE},
    "meetings": {p.ORG_MEETINGS_MANAGE},
    "audit-log": {p.ORG_AUDIT_READ},
    "jobs": {p.ORG_JOBS_READ},
}


class MeView(OdAPIView):
    """What the web app shows to this person. Every call is checked again, so this protects nothing."""

    access_rule = "self"

    def get(self, request):
        held = access.everything(request.user.id)
        anywhere = held["organization"].union(*held["departments"].values())
        departments = Department.objects.labelled(current_locale()).filter(
            Q(members__user=request.user) | Q(id__in=held["departments"])
        )
        return Response(
            {
                "id": request.user.id,
                "permissions": {
                    "organization": sorted(held["organization"]),
                    **{
                        kind: {str(id): sorted(keys) for id, keys in held[kind].items()}
                        for kind in ("departments", "folders", "projects", "types")
                    },
                },
                "departments": DepartmentName(departments.distinct(), many=True).data,
                "settings_pages": [page for page, enough in SETTINGS_PAGES.items() if enough & anywhere],
                "general_editable": p.ORG_SETTINGS_MANAGE in anywhere,
                "members_manage": p.ORG_PEOPLE_MANAGE in anywhere,
            }
        )
