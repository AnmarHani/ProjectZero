# SPDX-License-Identifier: AGPL-3.0-only

"""Clients and the projects done for them. Holders of `org.clients.manage` manage them and read them all.
Anybody else reads a client only through a project of it that they may open, and then only those projects."""

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from projectzero.core import audit, branding
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import ORG_CLIENTS_MANAGE, ORG_PROJECT_CREATE, ORGANIZATION, PROJECT, PROJECT_MANAGE
from projectzero.org import access
from projectzero.org.access import scoped
from projectzero.proj.client_models import Client, ClientProject, Contact
from plane.db.models import FileAsset

ENTITY_TYPE = "PZ_CLIENT_LOGO"

# `parts` names what changed, never what it was or became: notes and contacts are the client's business.
audit.register_action("client.created", "client")
audit.register_action("client.changed", "client", keys=("parts",))
audit.register_action("client.archived", "client")
audit.register_action("client.restored", "client")
audit.register_action("client.deleted", "client")
audit.register_action("project.clients_changed", "project", keys=("added", "removed"))


def manages(user_id):
    return access.can(user_id, ORG_CLIENTS_MANAGE, {ORGANIZATION: True})


def open_projects(user_id):
    """The projects of clients that the person may open."""
    projects, _ = access.readable(user_id)
    return projects


def visible(user_id):
    """The clients the person may read."""
    if manages(user_id):
        return Client.objects.all()
    linked = ClientProject.objects.filter(project__in=open_projects(user_id)).values("client")
    return Client.objects.filter(id__in=linked)


def find(user_id, client_id):
    if client := visible(user_id).filter(id=client_id).first():
        return client
    raise NotFound()


def listing(user_id, archived=False):
    """Of each client its name and logo, how many of its projects the person may open and how many contacts it has."""
    projects = open_projects(user_id)
    rows = (
        visible(user_id)
        .filter(**({} if archived else {"archived_at": None}))
        .annotate(contact_count=Count("contacts", distinct=True))
        .order_by("name", "id")
    )
    counts = dict(
        ClientProject.objects.filter(client__in=rows, project__in=projects)
        .values("client")
        .annotate(total=Count("project", distinct=True))
        .values_list("client", "total")
    )
    return [
        {**summary(client), "projects": counts.get(client.id, 0), "contacts": client.contact_count} for client in rows
    ]


def summary(client):
    return {
        "id": client.id,
        "name": client.name,
        "logo_url": logo_url(client),
        "archived_at": client.archived_at,
    }


def logo_url(client):
    """A new address after each change, so that nobody keeps an old picture."""
    return f"/api/pz/clients/{client.id}/logo/?v={client.logo_id}" if client.logo_id else None


def detail(user_id, client):
    """All that its page shows, with only those projects that the person may open."""
    projects = (
        open_projects(user_id)
        .filter(id__in=ClientProject.objects.filter(client=client).values("project"))
        .order_by("name", "id")
    )
    progress = _progress(user_id, projects)
    return {
        **summary(client),
        "notes": client.notes,
        "contacts": [
            {key: getattr(contact, key) for key in ("name", "role", "email", "phone", "note")}
            for contact in client.contacts.all()
        ],
        "projects": [
            {
                "id": project.id,
                "identifier": project.identifier,
                "name": project.name,
                "logo_props": project.logo_props,
                "archived": project.archived_at is not None,
                "progress": progress.get(project.id, {"done": 0, "total": 0}),
            }
            for project in projects
        ],
        "has_projects": ClientProject.objects.filter(client=client).exists(),
        "reports": _reports(user_id, client),
        "can": ["manage"] if manages(user_id) else [],
    }


def _reports(user_id, client):
    """The PDF reports made for the client about projects that the person may open."""
    from projectzero.proj import reports  # It asks here for the clients of a project.

    return [reports.shown(report, user_id) for report in reports.visible(user_id).filter(client=client)[:50]]


def _progress(user_id, projects):
    """Work items done and in all, of those the person may open. Cancelled ones count neither way."""
    items = scoped.work_items(user_id).queryset.filter(project__in=projects).exclude(state__group="cancelled")
    rows = (
        items.order_by()
        .values("project_id")
        .annotate(total=Count("id", distinct=True), done=Count("id", distinct=True, filter=Q(state__group="completed")))
    )
    return {row["project_id"]: {"done": row["done"], "total": row["total"]} for row in rows}


# Changes. Each is for a holder of `org.clients.manage`, and is one transaction with its audit entry.


def _check_manages(actor):
    if not manages(actor.id):
        raise Refused()


def _locked(client_id):
    if client := Client.objects.select_for_update().filter(id=client_id).first():
        return client
    raise NotFound()


@transaction.atomic
def create(actor, *, name, notes="", contacts=()):
    _check_manages(actor)
    client = Client.objects.create(name=name, notes=notes, created_by=actor)
    _set_contacts(client, contacts)
    audit.record("client.created", actor=actor, target_id=client.id)
    return client


@transaction.atomic
def update(actor, client_id, *, name=None, notes=None, contacts=None):
    """What is left out stays as it is. Contacts are sent whole, in order."""
    _check_manages(actor)
    client = _locked(client_id)
    parts = []
    for key, value in (("name", name), ("notes", notes)):
        if value is not None and value != getattr(client, key):
            setattr(client, key, value)
            parts.append(key)
    if contacts is not None and _contacts_of(client) != [_contact_values(each) for each in contacts]:
        _set_contacts(client, contacts)
        parts.append("contacts")
    if parts:
        client.save()
        audit.record("client.changed", actor=actor, target_id=client.id, after={"parts": parts})
    return client


@transaction.atomic
def set_logo(actor, client_id, image):
    """An `Image` from `branding.read_upload`, or None to remove the logo."""
    _check_manages(actor)
    client = _locked(client_id)
    old = client.logo_id
    if image is None and old is None:
        return client
    client.logo = image and FileAsset.objects.create(
        asset=ContentFile(image.data, name=f"logo.{branding.EXTENSIONS[image.type]}"),
        attributes={"type": image.type},
        size=len(image.data),
        entity_type=ENTITY_TYPE,
        is_uploaded=True,
    )
    client.save()
    if old:
        FileAsset.objects.filter(id=old).delete()
    audit.record("client.changed", actor=actor, target_id=client.id, after={"parts": ["logo"]})
    return client


@transaction.atomic
def archive(actor, client_id):
    _check_manages(actor)
    client = _locked(client_id)
    if client.archived_at is None:
        client.archived_at = timezone.now()
        client.save()
        audit.record("client.archived", actor=actor, target_id=client.id)
    return client


@transaction.atomic
def restore(actor, client_id):
    _check_manages(actor)
    client = _locked(client_id)
    if client.archived_at is not None:
        client.archived_at = None
        client.save()
        audit.record("client.restored", actor=actor, target_id=client.id)
    return client


@transaction.atomic
def delete(actor, client_id):
    """Only a client without projects. One with projects is archived instead."""
    _check_manages(actor)
    client = _locked(client_id)
    if ClientProject.objects.filter(client=client).exists():
        raise Conflict("client_has_projects", message_key="clients.has_projects")
    logo = client.logo_id
    audit.record("client.deleted", actor=actor, target_id=client.id)
    client.delete()
    if logo:
        FileAsset.objects.filter(id=logo).delete()


def _contact_values(contact):
    return {key: contact.get(key, "") for key in ("name", "role", "email", "phone", "note")}


def _contacts_of(client):
    return list(Contact.objects.filter(client=client).values("name", "role", "email", "phone", "note"))


def _set_contacts(client, contacts):
    Contact.objects.filter(client=client).delete()
    Contact.objects.bulk_create(
        Contact(client=client, sort_order=order, **_contact_values(contact)) for order, contact in enumerate(contacts)
    )


# A project's clients.


def may_set(user_id, project_id):
    return manages(user_id) or access.can(user_id, PROJECT_MANAGE, {PROJECT: project_id})


def of_project(user_id, project_id):
    """Whoever may open the project sees its clients, by name and logo."""
    if not open_projects(user_id).filter(id=project_id).exists():
        raise NotFound()
    linked = ClientProject.objects.filter(project_id=project_id).values("client")
    return {
        "clients": [summary(client) for client in Client.objects.filter(id__in=linked).order_by("name", "id")],
        "can": ["set"] if may_set(user_id, project_id) else [],
    }


def choices(user_id):
    """Clients that a project can be given: those not archived, by name and logo. For whoever manages the clients or a
    project, or may make one."""
    makes = access.can(user_id, ORG_PROJECT_CREATE, {ORGANIZATION: True})
    if not (makes or manages(user_id) or access.places_with(user_id, PROJECT_MANAGE)):
        raise Refused()
    return [summary(client) for client in Client.objects.filter(archived_at=None).order_by("name", "id")]


@transaction.atomic
def set_for_project(actor, project_id, client_ids):
    """Replace the clients of a project. An archived client can stay on it, but none can be added."""
    if not open_projects(actor.id).filter(id=project_id).exists():
        raise NotFound()
    if not may_set(actor.id, project_id):
        raise Refused()
    wanted, now = (
        set(client_ids),
        set(ClientProject.objects.filter(project_id=project_id).values_list("client", flat=True)),
    )
    added, removed = wanted - now, now - wanted
    if Client.objects.filter(id__in=added, archived_at=None).count() != len(added):
        raise Conflict("client_not_available", message_key="clients.not_available")
    ClientProject.objects.filter(project_id=project_id, client__in=removed).delete()
    ClientProject.objects.bulk_create(ClientProject(project_id=project_id, client_id=each) for each in added)
    if added or removed:
        audit.record(
            "project.clients_changed",
            actor=actor,
            target_id=project_id,
            project_id=project_id,
            after={"added": len(added), "removed": len(removed)},
        )
