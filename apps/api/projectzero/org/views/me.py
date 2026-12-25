# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from rest_framework.response import Response

from projectzero.core import by_token, hooks, permissions as p
from projectzero.core.calendar import working_week
from projectzero.core.i18n import current_locale
from projectzero.core.models import OrgSettings
from projectzero.core.views import PzAPIView
from projectzero.org import access
from projectzero.org.models import Department
from projectzero.org.views.departments import DepartmentName
from projectzero.org.workspace import the_workspace

# A page in the settings -> the permissions of which one is enough to see it.
SETTINGS_PAGES = {
    "setup-guide": {p.ORG_SETTINGS_MANAGE},
    "departments": {
        p.ORG_GROUPS_MANAGE,
        p.ORG_DEPARTMENTS_MANAGE,
        p.DEPT_MEMBERS_MANAGE,
        p.DEPT_SETTINGS_MANAGE,
        p.DEPT_STRUCTURE_MANAGE,
    },
    "roles": {p.ORG_ROLES_MANAGE, p.ORG_ACCESS_MANAGE},
    "statuses": {p.ORG_SETTINGS_MANAGE},
    "labels": {p.ORG_SETTINGS_MANAGE},
    "sign-in": {p.ORG_SIGNIN_MANAGE},
    "email": {p.ORG_EMAIL_MANAGE},
    "ai": {p.ORG_AI_MANAGE},
    "connected-apps": {p.ORG_MEETINGS_MANAGE},
    "automations": {p.ORG_SETTINGS_MANAGE},
    "api": {p.ORG_TOKENS_MANAGE, p.ORG_SERVICE_ACCOUNTS_MANAGE},
    "audit-log": {p.ORG_AUDIT_READ},
    "emergency-access": {p.ORG_EMERGENCY_USE},
    "server": {p.ORG_SETTINGS_MANAGE},
    "jobs": {p.ORG_JOBS_READ},
}


class MeView(PzAPIView):
    """What the web app shows to this person. Every call is checked again, so this protects nothing."""

    access_rule = "self"

    def get(self, request):
        if used := by_token.current():
            return Response(_about(request.user, used))
        held = access.everything(request.user.id)
        anywhere = held["organization"].union(*held["departments"].values())
        departments = Department.objects.labelled(current_locale()).filter(
            Q(members__user=request.user) | Q(id__in=held["departments"])
        )
        team_tab = hooks.call("my_teams_tab", request.user.id)
        return Response(
            {
                "id": request.user.id,
                "tabs": [{"key": "my_teams", "count": team_tab["count"]}] if team_tab else [],
                "permissions": {
                    "organization": sorted(held["organization"]),
                    **{
                        kind: {str(id): sorted(keys) for id, keys in sorted(held[kind].items())}
                        for kind in ("departments", "folders", "projects", "types")
                    },
                },
                "departments": DepartmentName(departments.distinct(), many=True).data,
                "settings_pages": [page for page, enough in SETTINGS_PAGES.items() if enough & anywhere],
                "general_editable": p.ORG_SETTINGS_MANAGE in anywhere,
                "members_manage": p.ORG_PEOPLE_MANAGE in anywhere,
                "working_days": sorted(working_week().workdays),
                # Whether a server of the organization turns speech into text, or each browser does it by itself.
                "speech": hooks.call("speech_is_connected", default=False),
                # The projects whose reports this person may read, for the tab of each.
                "reports": hooks.call("projects_with_reports", request.user.id, default=[]),
            }
        )


def _about(user, used):
    """What a program asks first: whose token it has, and what it may do with it."""
    workspace = the_workspace()
    return {
        "id": user.id,
        "display_name": user.display_name,
        "email": user.email,
        "locale": current_locale(),
        "organization": {"name": workspace.name, "slug": workspace.slug, "timezone": OrgSettings.get().timezone},
        "token": {"id": used.id, "name": used.name, "areas": used.areas, "places": used.places},
    }
