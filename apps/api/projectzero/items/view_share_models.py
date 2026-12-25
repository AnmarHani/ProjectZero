# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import models

from projectzero.core.models import PzModel


class ViewShare(PzModel):
    """One optional audience for a private Plane view. This never grants project access."""

    view = models.OneToOneField("db.IssueView", on_delete=models.CASCADE, related_name="pz_share")
    audience = models.ForeignKey("pz_org.Audience", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_items_view_share"
