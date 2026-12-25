# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q
from django.utils import timezone

from projectzero.core.models import PzModel


class TokenQuerySet(models.QuerySet):
    def not_over(self):
        """Neither revoked nor at their end. Those of the people may still be paused, see `projectzero.org.tokens`."""
        return self.filter(Q(expires_at=None) | Q(expires_at__gt=timezone.now()), revoked_at=None)


class Token(PzModel):
    """Lets a program work with the rights of an account, or with a part of them. The secret itself is never kept."""

    account = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=100)
    # {area: "read" or "write"}, see `projectzero.org.tokens.areas`.
    areas = models.JSONField()
    # [{"project": ID} or {"department": ID}], or None for everything that the account has.
    places = models.JSONField(null=True)
    expires_at = models.DateTimeField(null=True)
    # {"id", "name", "host"} of a program that its person let in by signing in, see `projectzero.org.connect`.
    program = models.JSONField(null=True)
    made_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    revoked_at = models.DateTimeField(null=True)
    revoked_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    last_used_at = models.DateTimeField(null=True)

    objects = TokenQuerySet.as_manager()

    class Meta:
        db_table = "pz_org_token"


class TokenSecret(PzModel):
    """What opens a token. After a rotation the one before may go on for a day.

    A connection has a new one every hour, and beside it one that `renews`: it gets the next two, its `heirs`, and opens
    nothing. That one ends only by being used.
    """

    token = models.ForeignKey(Token, on_delete=models.CASCADE, related_name="secrets")
    # SHA-256 is enough, because the secret is 256 random bits and nothing that somebody thought of.
    digest = models.CharField(max_length=64, unique=True)
    last_four = models.CharField(max_length=4)
    ends_at = models.DateTimeField(null=True)
    renews = models.BooleanField(default=False)
    # Only for those of a connection: the one that it came after, and when it was used first.
    after = models.ForeignKey("self", null=True, on_delete=models.SET_NULL, related_name="heirs")
    used_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_org_token_secret"
