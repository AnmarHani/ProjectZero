# SPDX-License-Identifier: AGPL-3.0-only

"""Shared templates whose owner left (FR-24.54, design 11.14).

Such a template stays usable by whoever it is shared with. Who looks after the organization's settings lists them with
`GET templates/orphans/`, gives one to somebody else with `PUT templates/{id}/owner/`, or deletes it with
`DELETE templates/{id}/`. They learn its name, its kind and how many it reaches, and nothing of what is in it: there is
no permission that opens templates.
"""

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import audit, i18n
from orgdesk.core.errors import Invalid, NotFound
from orgdesk.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, audience, people
from orgdesk.proj.template_models import Template, TemplatePlace

audit.register_action("template.handed_over", "template", keys=("owner",))


def orphans():
    """Shared, no example, and its owner deactivated or gone."""
    shared = Q(audience__isnull=False) | Q(id__in=TemplatePlace.objects.values("template"))
    left = Q(owner=None) | Q(owner__is_active=False)
    return Template.objects.filter(shared, left, example_key=None)


def looked_after(user_id, template_id):
    """The orphan, locked, for who may hand it over or delete it; otherwise None."""
    if not access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True}):
        return None
    return orphans().select_for_update(of=("self",)).filter(id=template_id).first()


class OrphansView(OdAPIView):
    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        locale = i18n.current_locale()
        rows = (
            orphans()
            .select_related("owner")
            .annotate(place_count=Count("places", distinct=True))
            .order_by("name_en", "name_ar", "id")
        )
        return Response(
            {
                "results": [
                    {
                        "id": template.id,
                        "kind": template.kind,
                        "name": i18n.name(template.name_en, template.name_ar, locale),
                        "owner": template.owner
                        and {"id": template.owner.id, "display_name": template.owner.display_name},
                        "audience": len(audience.members(template.audience_id)) if template.audience_id else 0,
                        "places": template.place_count,
                        "uses": template.uses,
                        "last_used_at": template.last_used_at,
                    }
                    for template in rows
                ]
            }
        )


class NewOwner(serializers.Serializer):
    owner = serializers.UUIDField()


class OwnerView(OdAPIView):
    access_rule = ORG_SETTINGS_MANAGE

    def put(self, request, template_id):
        serializer = NewOwner(data=request.data)
        if not serializer.is_valid():
            raise Invalid("invalid_owner", {"fields": {"owner": "invalid"}}, message_key="templates.invalid_owner")
        owner = people.active().filter(id=serializer.validated_data["owner"]).first()
        if owner is None:
            raise Invalid("invalid_owner", {"fields": {"owner": "not_found"}}, message_key="templates.invalid_owner")
        with transaction.atomic():
            template = looked_after(request.user.id, template_id)
            if template is None:
                raise NotFound()
            before = template.owner_id
            template.owner = owner
            template.save(update_fields=["owner", "updated_at"])
            audit.record(
                "template.handed_over",
                actor=request.user,
                target_id=template.id,
                before={"owner": before and str(before)},
                after={"owner": str(owner.id)},
            )
        return Response({"id": template.id, "owner": {"id": owner.id, "display_name": owner.display_name}})
