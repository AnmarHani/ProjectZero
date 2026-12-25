# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models


class UnscopedAccess(RuntimeError):
    """Somebody asked for what is in requests without saying who reads it."""


class ScopedManager(models.Manager):
    """For every table with something of a request in it. There is no way to ask for its rows by accident.

    The manager of each table adds `visible_to(user_id)`. A test lists every call of `system`.
    """

    def get_queryset(self):
        raise UnscopedAccess("Say who reads them: `visible_to`, or `system` where nobody does")

    def system(self, reason):
        """All rows, for work that no person sees the result of."""
        return self._rows()

    def _rows(self):
        return super().get_queryset()
