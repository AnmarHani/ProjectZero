# SPDX-License-Identifier: AGPL-3.0-only

"""Which project the bookings of each Calendly event type go to ("Where a booking lands").

No link, no Meeting. A link is made, changed and removed by a holder of `org.meetings.manage`, into a project they may
name anyway. The managers of the projects concerned are told, because the project's members will see the
participants. Every change is in the audit log with IDs only.
"""

from django.db import transaction

from projectzero.core import audit, notify
from projectzero.core.errors import NotFound
from projectzero.core.permissions import ORG_ACCESS_MANAGE, ORGANIZATION
from projectzero.items.calendly_models import CalendlyLink
from projectzero.org import access
from projectzero.org.access import managers, places
from plane.db.models import Project

CHANGED = "calendly.link_changed"
LINKED = "meetings.linked"
UNLINKED = "meetings.unlinked"

audit.register_action(CHANGED, "instance", keys=("event_type", "project"))
notify.register_kind(LINKED, about_item=False)
notify.register_kind(UNLINKED, about_item=False)


def nameable(user_id):
    """The projects a person may link to: all of them with `org.access.manage`, as `GET /api/pz/places/` shows them,
    otherwise the ones they can read. Archived projects are among them, because a link may already point there."""
    if access.can(user_id, ORG_ACCESS_MANAGE, {ORGANIZATION: True}):
        return places.projects()
    return access.readable(user_id)[0]


def locked(event_type):
    """Recheck the destination after the network call. Keep it active and linked until the booking is saved."""
    return (
        CalendlyLink.objects.select_for_update(of=("self", "project"), no_key=True)
        .select_related("project")
        .filter(event_type=event_type, project__archived_at=None, project__deleted_at=None)
        .first()
    )


def saved():
    """{event type URI: link} for the links whose project still exists."""
    rows = CalendlyLink.objects.filter(project__deleted_at=None).select_related("project")
    return {row.event_type: row for row in rows}


def project_of(link):
    """What the settings page shows about the project of a link. Its name is shown to whoever may link."""
    if link is None:
        return None
    project = link.project
    return {"id": project.id, "label": project.name, "archived": project.archived_at is not None}


def refresh_copies(found):
    """Keep the names of linked event types as Calendly has them now, for when it cannot be read."""
    for row in CalendlyLink.objects.select_for_update().filter(event_type__in=[each["uri"] for each in found]):
        now = next(each for each in found if each["uri"] == row.event_type)
        if (row.name, row.owner) != (now["name"], now["owner"]):
            row.name, row.owner = now["name"], now["owner"]
            row.save(update_fields=["name", "owner", "updated_at"])


def change(actor, event_type, project_id, *, name="", owner=""):
    """Link `event_type` to a project, move the link to another one, or remove it with `project_id` None.

    The caller has checked that Calendly has the event type. A project the actor may not name is not found.
    Returns the link, or None once it is removed.
    """
    with transaction.atomic():
        if project_id is not None:
            projects = nameable(actor.id).select_for_update(no_key=True)
            if not projects.filter(id=project_id, archived_at=None).exists():
                raise NotFound()
        link = CalendlyLink.objects.select_for_update().filter(event_type=event_type).first()
        before = link.project_id if link else None
        if link is None and project_id is None:
            return None
        if link is None:
            link = CalendlyLink(event_type=event_type, created_by=actor)
        link.name, link.owner = name or link.name, owner or link.owner
        if project_id is None:
            link.delete()
        else:
            link.project_id = project_id
            link.save()
        if before != project_id:
            _record(actor, event_type, before, project_id)
            _tell(actor, link.name, before, project_id)
        return None if project_id is None else CalendlyLink.objects.select_related("project").get(id=link.id)


def remove_all(actor):
    """When Calendly is disconnected. In the caller's transaction."""
    for link in CalendlyLink.objects.select_for_update():
        link.delete()
        _record(actor, link.event_type, link.project_id, None)
        _tell(actor, link.name, link.project_id, None)


def _record(actor, event_type, before, after):
    audit.record(
        CHANGED,
        actor=actor,
        before={"event_type": event_type, "project": before and str(before)},
        after={"event_type": event_type, "project": after and str(after)},
    )


def _tell(actor, name, before, after):
    """The managers of the project that lost the link and of the one that got it, but not the person who did it."""
    for kind, project_id in ((UNLINKED, before), (LINKED, after)):
        if project_id is None:
            continue
        project = Project.objects.filter(id=project_id).values_list("name", flat=True).first()
        if project is None:
            continue
        people = set(managers.project_managers(project_id)) - {actor.id}
        if not people:
            continue
        notify.send(
            kind,
            people,
            place={"project": project_id},
            title_key=f"calendly.{kind.split('.')[1]}_title",
            text_key=f"calendly.{kind.split('.')[1]}_text",
            params={"project": project, "admin": actor.display_name, "type": name},
        )
