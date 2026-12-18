# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.core.models import OdModel


class CalendlyLink(OdModel):
    """Bookings of this Calendly event type become Meetings in this project (design 11.12, "Where a booking lands").

    `name` and `owner` are copies, so that the settings page can show a link while Calendly cannot be read.
    """

    # Calendly's URI of the event type, checked by `calendly.client.uri` before it is stored. Never opened.
    event_type = models.CharField(max_length=300, unique=True)
    name = models.CharField(max_length=200, blank=True, default="")
    owner = models.CharField(max_length=200, blank=True, default="")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    created_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "od_items_calendly_link"
