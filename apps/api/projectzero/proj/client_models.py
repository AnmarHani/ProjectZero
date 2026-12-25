# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's clients and the projects done for them . Written only by
`projectzero.proj.clients`. Clients and their contacts never sign in: a contact is a record, not a person."""

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel

NAME_LENGTH = 120
NOTES_LENGTH = 5000
MOST_CONTACTS = 50


class Client(PzModel):
    name = models.CharField(max_length=NAME_LENGTH)
    logo = models.ForeignKey("db.FileAsset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    notes = models.TextField(blank=True, default="")
    # Archived, never deleted while it has projects.
    archived_at = models.DateTimeField(null=True)
    created_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_proj_client"
        constraints = [models.CheckConstraint(condition=~Q(name=""), name="pz_proj_client_has_a_name")]


class Contact(PzModel):
    """Somebody at the client. Shown only to those who may read the client."""

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=NAME_LENGTH)
    role = models.CharField(max_length=NAME_LENGTH, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_proj_client_contact"
        ordering = ["sort_order", "created_at"]
        constraints = [models.CheckConstraint(condition=~Q(name=""), name="pz_proj_client_contact_has_a_name")]


class ClientProject(PzModel):
    """A project done for a client. A client with projects cannot be deleted, so the client is protected here."""

    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="+")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="pz_clients")

    class Meta:
        db_table = "pz_proj_client_project"
        constraints = [models.UniqueConstraint(fields=["client", "project"], name="pz_proj_client_project_once")]
