# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import models

from projectzero.core.models import PzModel


class DocShare(PzModel):
    """Selected readers of a document. A share cannot grant project access."""

    page = models.OneToOneField("db.Page", on_delete=models.CASCADE, related_name="pz_share")
    audience = models.ForeignKey("pz_org.Audience", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_org_doc_share"
