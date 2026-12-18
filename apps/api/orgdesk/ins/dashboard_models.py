# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.core.models import OdModel
from orgdesk.items.field_models import Named


class Dashboard(Named):
    """Holds no access: whoever it is shared with sees the numbers of what they may open themselves."""

    owner = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    filters = models.JSONField(default=dict)
    view_audience = models.ForeignKey("od_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    edit_audience = models.ForeignKey("od_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    # Grows with every change of the layout or the cards, so that a grid that saves late can tell.
    version = models.PositiveIntegerField(default=1)
    # Empty until a project shows its dashboards and the ready-made ones exist.
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    ready_made_key = models.CharField(max_length=64, null=True, unique=True)

    class Meta:
        db_table = "od_ins_dashboard"
        constraints = [models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="od_ins_dashboard_has_a_name")]


class Card(OdModel):
    """A widget on screen. `spec` is checked by `orgdesk.ins.spec.check`."""

    dashboard = models.ForeignKey(Dashboard, on_delete=models.CASCADE, related_name="cards")
    kind = models.CharField(max_length=8)
    title = models.CharField(max_length=255, blank=True, default="")
    spec = models.JSONField()
    layout = models.JSONField()
    # Grows when `kind` or `spec` changes, for a cache of its numbers if one is ever needed.
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "od_ins_card"
