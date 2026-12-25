# SPDX-License-Identifier: AGPL-3.0-only

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from projectzero.core.models import PzModel


class StickyPin(PzModel):
    """Where a sticky floats on the screen of its owner. A sticky without this row is in the list."""

    _SHARE = [MinValueValidator(0), MaxValueValidator(1)]

    sticky = models.OneToOneField("db.Sticky", on_delete=models.CASCADE, related_name="pz_pin")
    # The share of the free space that is at its left and above it, so that it fits another screen: 0 stands at the
    # left edge of the window, 1 at the right one.
    x = models.FloatField(default=1, validators=_SHARE)
    y = models.FloatField(default=0, validators=_SHARE)
    # In pixels
    width = models.PositiveSmallIntegerField(default=280, validators=[MinValueValidator(180), MaxValueValidator(5000)])
    height = models.PositiveSmallIntegerField(default=240, validators=[MinValueValidator(120), MaxValueValidator(5000)])
    # The highest is on top
    order = models.PositiveIntegerField(default=0)
    folded = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_sticky_pin"
