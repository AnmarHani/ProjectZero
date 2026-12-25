# SPDX-License-Identifier: AGPL-3.0-only

"""The event types of the connected Calendly organization joined with their links.

event_types.listed(admin)                       # {results, projects, problem}
event_types.link(admin, uri, project_id)        # project_id None removes the link
"""

from django.db import transaction

from projectzero.core import secrets
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.items.calendly import client, connection, links


class Unread(Exception):
    def __init__(self, problem):
        super().__init__(problem)
        self.problem = problem


def listed(user):
    """Calendly's list joined with the links. When Calendly cannot be read, the saved links and the `problem`.

    A deleted event type is listed only while a link points at it, as `gone`, and so is a linked one that Calendly no
    longer lists. `projects` are those the person may link to, without the archived ones."""
    try:
        found, generation = _read()
        with transaction.atomic():
            if not connection.current(generation):
                raise Unread("no_answer" if connection.is_connected() else "not_connected")
            links.refresh_copies(found)
            saved = links.saved()
    except Unread as unread:
        rows, problem = [_row(None, link) for link in links.saved().values()], unread.problem
    else:
        rows = [_row(each, saved.get(each["uri"])) for each in found if not each["deleted"] or each["uri"] in saved]
        listed_uris = {each["uri"] for each in found}
        rows += [_row(None, link, gone=True) for uri, link in saved.items() if uri not in listed_uris]
        problem = None
    projects = links.nameable(user.id).filter(archived_at=None).order_by("name").values_list("id", "name")
    return {
        "results": sorted(rows, key=lambda row: (row["name"].casefold(), row["uri"])),
        "projects": [{"id": id, "label": label} for id, label in projects],
        "problem": problem,
    }


def link(user, event_type, project_id):
    """Link, move or remove. Returns the row as `listed` shows it."""
    try:
        client.uri(event_type, "event_types")
    except client.CalendlyError:
        raise Invalid("unknown_event_type", message_key="calendly.unknown_event_type") from None
    if project_id is None:
        before = links.saved().get(event_type)
        links.change(user, event_type, None)
        name, owner = (before.name, before.owner) if before else ("", "")
        return _row(None, None, uri=event_type, name=name, owner=owner)
    if not links.nameable(user.id).filter(id=project_id, archived_at=None).exists():
        raise NotFound()
    try:
        event_types, generation = _read()
        found = next((each for each in event_types if each["uri"] == event_type and not each["deleted"]), None)
    except Unread as unread:
        if unread.problem == "not_connected":
            raise Conflict("calendly_not_connected", message_key="calendly.not_connected") from None
        details, key = {"problem": unread.problem}, unread.problem
        if key == "scope_missing":
            details["scopes"], key = ", ".join(connection.SCOPES), "scope_missing_unnamed"
        raise Invalid("calendly_unreadable", details, message_key=f"calendly.{key}") from None
    if found is None:
        raise Invalid("unknown_event_type", message_key="calendly.unknown_event_type")
    with transaction.atomic():
        if not connection.current(generation):
            if connection.is_connected():
                raise Conflict("calendly_unreadable", message_key="calendly.no_answer")
            raise Conflict("calendly_not_connected", message_key="calendly.not_connected")
        saved = links.change(user, event_type, project_id, name=found["name"], owner=found["owner"])
    return _row(found, saved)


def _read():
    """Every event type of the connected organization, or `Unread` with the reason."""
    credentials = connection.for_read(scheduled=False)
    if not credentials:
        raise Unread("unreadable" if secrets.is_set(connection.TOKEN) else "not_connected")
    token, organization, generation = credentials
    try:
        with client.open(token) as calendly:
            return calendly.event_types(organization), generation
    except client.CalendlyError as error:
        raise Unread(error.code) from None


def _row(found, link, *, gone=False, uri="", name="", owner=""):
    """`found` is Calendly's event type, `link` the saved one. Either may be None."""
    return {
        "uri": found["uri"] if found else (link.event_type if link else uri),
        "name": found["name"] if found else (link.name if link else name),
        "owner": found["owner"] if found else (link.owner if link else owner),
        "kind": found["kind"] if found else "",
        # Not known while Calendly cannot be read.
        "active": found["active"] if found else None,
        "gone": gone or bool(found and found["deleted"]),
        "project": links.project_of(link),
    }
