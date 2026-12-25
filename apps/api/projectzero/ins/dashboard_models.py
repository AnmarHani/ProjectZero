# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel
from projectzero.items.field_models import Named


class Dashboard(Named):
    """Holds no access: whoever it is shared with sees the numbers of what they may open themselves."""

    owner = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    # The question it answers, in one line and in the language of who wrote it.
    description = models.CharField(max_length=255, blank=True, default="")
    filters = models.JSONField(default=dict)
    view_audience = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    edit_audience = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    # Grows with every change of the layout or the cards, so that a grid that saves late can tell.
    version = models.PositiveIntegerField(default=1)
    # Legacy ownerless reports only. A manager can recover one as a private copy.
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    ready_made_key = models.CharField(max_length=64, null=True, unique=True)

    class Meta:
        db_table = "pz_ins_dashboard"
        constraints = [models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_ins_dashboard_has_a_name")]


class Card(PzModel):
    """A widget on screen. `spec` is checked by `projectzero.ins.spec.check`."""

    dashboard = models.ForeignKey(Dashboard, on_delete=models.CASCADE, related_name="cards")
    kind = models.CharField(max_length=24)
    title = models.CharField(max_length=255, blank=True, default="")
    spec = models.JSONField()
    layout = models.JSONField()
    # Grows when `kind` or `spec` changes, for a cache of its numbers if one is ever needed.
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "pz_ins_card"


class Pin(PzModel):
    """A dashboard that a person keeps at the top of their own list. Nobody else learns of it."""

    dashboard = models.ForeignKey(Dashboard, on_delete=models.CASCADE, related_name="pins")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_ins_pin"
        constraints = [models.UniqueConstraint(fields=["dashboard", "user"], name="pz_ins_pin_once")]
