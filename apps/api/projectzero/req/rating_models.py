# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""One private rating per resolved request."""

from django.db import models

from projectzero.core.models import PzModel
from projectzero.core.permissions import DEPT_REQUESTS_ASSIGN
from projectzero.req.models import Request, ScopedManager


class RatingManager(ScopedManager):
    def visible_to(self, user_id):
        from projectzero.org import access, service_accounts

        requests = Request.objects.visible_to(user_id, include_emergency=False).filter(
            models.Q(requester_id=user_id)
            | models.Q(submitted_by_id=user_id)
            | models.Q(submitted_by__in=service_accounts.looked_after_by(user_id))
            | models.Q(type_id__in=access.types_with(user_id, DEPT_REQUESTS_ASSIGN))
        )
        return self._rows().filter(request_id__in=requests.values("pk"))


class Rating(PzModel):
    id = None
    request = models.OneToOneField(Request, primary_key=True, on_delete=models.CASCADE, related_name="+")
    score = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=1000, blank=True, default="")
    rated_at = models.DateTimeField()
    editable_until = models.DateTimeField()

    objects = RatingManager()

    class Meta:
        db_table = "pz_req_rating"
        constraints = [models.CheckConstraint(condition=models.Q(score__range=(1, 5)), name="pz_req_rating_stars")]
