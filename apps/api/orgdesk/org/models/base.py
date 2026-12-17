# SPDX-License-Identifier: AGPL-3.0-only

from functools import wraps

from django.db import models

from orgdesk.core.models import OdModel
from orgdesk.org import changes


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


class OrgModel(OdModel):
    """Written only inside `changes.change`. Deleting a Plane row still removes ours by reference."""

    objects = OrgQuerySet.as_manager()

    save = _in_a_change(OdModel.save)
    delete = _in_a_change(OdModel.delete)

    class Meta:
        abstract = True
