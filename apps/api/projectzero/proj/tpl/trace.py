# SPDX-License-Identifier: AGPL-3.0-only

"""What a work item, a cycle or a project was made from, for the line "Made from ..." on its page.

Only for what the caller can open. The template is named only to who may see it, so a template's name does not travel
with the work it made; the template of a row is empty once the template is deleted.
"""

from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.org import access
from projectzero.proj.template_models import MadeFrom
from projectzero.proj.tpl import sharing
from plane.db.models import Cycle

MOST = 200


def read(user_id, work_items, cycles, projects, locale):
    readable = access.readable(user_id)[0]
    items = access.visible_issue_ids(user_id, work_items) if work_items else set()
    open_cycles = Cycle.objects.filter(id__in=cycles, project__in=readable).values("id")
    open_projects = readable.filter(id__in=projects).values("id")
    rows = list(
        MadeFrom.objects.filter(Q(issue__in=items) | Q(cycle__in=open_cycles) | Q(project__in=open_projects))
        .select_related("made_by")
        .order_by("made_at")
    )
    templates = {row.template_id for row in rows if row.template_id}
    seen = set(sharing.visible_to(user_id).filter(id__in=templates).values_list("id", flat=True))
    made = {}
    for row in rows:
        shown = row.template_id in seen
        by = row.made_by
        made[str(row.issue_id or row.cycle_id or row.project_id)] = {
            "template": {
                "id": str(row.template_id),
                "label": i18n.label(row.template_name_en, row.template_name_ar, locale),
            }
            if shown
            else None,
            "version": row.version_number if shown else None,
            "by": {"id": str(by.id), "display_name": by.display_name} if by else None,
            "at": row.made_at.isoformat(),
        }
    return made


class Asked(serializers.Serializer):
    work_items = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    cycles = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    projects = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)


class MadeFromView(PzAPIView):
    """`POST made-from/read/`: `{work_items, cycles, projects}`, at most 200 IDs, gives `{made: {id: {template,
    version, by, at}}}` for what the caller can open and was made from a template."""

    access_rule = "signed_in"

    def post(self, request):
        body = Asked(data=request.data)
        body.is_valid(raise_exception=True)
        asked = body.validated_data
        if sum(len(ids) for ids in asked.values()) > MOST:
            raise Invalid("too_many_ids", {"limit": MOST}, message_key="templates.too_many_ids")
        made = read(request.user.id, asked["work_items"], asked["cycles"], asked["projects"], i18n.current_locale())
        return Response({"made": made})
