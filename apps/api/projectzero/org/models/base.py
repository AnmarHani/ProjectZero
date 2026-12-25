# SPDX-License-Identifier: AGPL-3.0-only

from functools import wraps

from django.db import models
from django.db.models import Q, Value
from django.db.models.functions import Coalesce, Lower, NullIf

from projectzero.core.models import PzModel
from projectzero.org import changes


def _in_a_change(method):
    @wraps(method)
    def write(self, *args, **kwargs):
        changes.require()
        return method(self, *args, **kwargs)

    return write


class OrgQuerySet(models.QuerySet):
    update = _in_a_change(models.QuerySet.update)
    delete = _in_a_change(models.QuerySet.delete)
    bulk_create = _in_a_change(models.QuerySet.bulk_create)


class OrgModel(PzModel):
    """Written only inside `changes.change`. Deleting a Plane row still removes ours by reference."""

    objects = OrgQuerySet.as_manager()

    save = _in_a_change(PzModel.save)
    delete = _in_a_change(PzModel.delete)

    class Meta:
        abstract = True


class NamedQuerySet(OrgQuerySet):
    def labelled(self, locale):
        """Sorted by `label`, which is the name that `projectzero.core.i18n.label` would choose."""
        first, other = ("name_ar", "name_en") if locale == "ar" else ("name_en", "name_ar")
        return self.annotate(label=Coalesce(NullIf(first, Value("")), other)).order_by(Lower("label"), "id")


class NamedModel(OrgModel):
    """Has a name in English, in Arabic, or both."""

    name_en = models.CharField(max_length=255, blank=True, default="")
    name_ar = models.CharField(max_length=255, blank=True, default="")

    objects = NamedQuerySet.as_manager()

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="%(app_label)s_%(class)s_has_a_name")
        ]
