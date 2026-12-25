# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel


class Program(PzModel):
    """A program that registered itself, for those that have no description at an address of their own. Its ID is its
    row's. Until somebody lets it in it lasts a day."""

    name = models.CharField(max_length=100)
    # The addresses that it may be returned to.
    returns = models.JSONField()
    used_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_org_program"


class ConnectCode(PzModel):
    """What a person allowed a program, until the program fetches it with the code. The code itself is never kept."""

    digest = models.CharField(max_length=64, unique=True)
    account = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    # As in `Token`, where they go. The address and the challenge say who may fetch it.
    program = models.JSONField()
    areas = models.JSONField()
    places = models.JSONField(null=True)
    expires_at = models.DateTimeField(null=True)
    address = models.TextField()
    challenge = models.CharField(max_length=43)
    ends_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)
    token = models.ForeignKey("pz_org.Token", null=True, on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_org_connect_code"

    @property
    def name(self):
        return self.program["name"]
