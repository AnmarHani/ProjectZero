# SPDX-License-Identifier: AGPL-3.0-only

"""Stickies that float over every page. Plane's stickies answer and take one more field, `pin`: null for a sticky in the
list, or where it stands on the screen."""

from django.db import transaction
from rest_framework import serializers

from projectzero.core import i18n
from projectzero.items.sticky_pin_models import StickyPin
from plane.db.models import Sticky, User

MOST = 10


def narrowed(stickies, request):
    """`?pinned=true` leaves only the stickies that float, and `?pinned=false` only the others."""
    pinned = {"true": True, "false": False}.get(request.query_params.get("pinned"))
    stickies = stickies.select_related("pz_pin")
    return stickies if pinned is None else stickies.filter(pz_pin__isnull=not pinned)


def put(sticky, pin):
    """Let it float, change where it stands, or take it back to the list. Call it inside a transaction."""
    if pin is None:
        StickyPin.objects.filter(sticky=sticky).delete()
        return
    if not StickyPin.objects.filter(sticky=sticky).exists():
        # Two tabs that pin at once wait for each other here.
        User.objects.select_for_update(no_key=True).filter(pk=sticky.owner_id).first()
        if StickyPin.objects.filter(sticky__owner=sticky.owner_id, sticky__deleted_at=None).count() >= MOST:
            raise serializers.ValidationError({"error": i18n.t("stickies.at_most", most=MOST)})
    StickyPin.objects.update_or_create(sticky=sticky, defaults=pin)


class PinSerializer(serializers.ModelSerializer):
    class Meta:
        model = StickyPin
        fields = ["x", "y", "width", "height", "order", "folded"]


class WithPin(serializers.ModelSerializer):
    """Put this before the base of Plane's serializer of stickies, and it reads and writes `pin` as well."""

    def get_fields(self):
        return super().get_fields() | {"pin": PinSerializer(source="pz_pin", allow_null=True, required=False)}

    def save(self, **kwargs):
        values = self.validated_data
        has_pin, pin = "pz_pin" in values, values.pop("pz_pin", None)
        with transaction.atomic():
            if self.instance:
                # A save writes every column. It starts from what is there now, so that a text and a colour that are
                # saved at the same moment both stay.
                self.instance = Sticky.objects.select_for_update().get(pk=self.instance.pk)
            if values or not self.instance:
                super().save(**kwargs)
            if has_pin:
                put(self.instance, pin)
        return self.instance
