# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import models

from projectzero.core import brand_colour
from projectzero.core.models import PzModel

PRODUCT_NAME = "ProjectZero"
BRANDING_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")


def _image():
    return models.ForeignKey("db.FileAsset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")


class Branding(PzModel):
    """How the organization looks. One row: read it with `branding.current()`, change it with `branding.update()`."""

    id = models.UUIDField(primary_key=True, default=BRANDING_ID, editable=False)
    product_name = models.CharField(max_length=64, default=PRODUCT_NAME)
    logo_light = _image()
    logo_dark = _image()
    favicon = _image()
    # None means the default colour.
    primary_color = models.CharField(max_length=7, null=True, blank=True)
    support_label = models.CharField(max_length=100, blank=True, default="")
    # An email address or an https address.
    support_target = models.CharField(max_length=500, blank=True, default="")
    # Lists of {title_en, title_ar, url}.
    help_links = models.JSONField(default=list, blank=True)
    home_shortcuts = models.JSONField(default=list, blank=True)
    # Goes up by one on every change, so that a kept copy can be told from a new one.
    version = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "pz_core_branding"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=BRANDING_ID), name="pz_core_branding_one_row"),
            models.CheckConstraint(
                condition=models.Q(primary_color__regex=r"^#[0-9A-F]{6}$"), name="pz_core_branding_colour"
            ),
        ]

    @property
    def seed(self):
        """The colour that all accent colours are made from."""
        return self.primary_color or brand_colour.DEFAULT_SEED

    @property
    def tokens(self):
        return brand_colour.tokens(self.seed)
