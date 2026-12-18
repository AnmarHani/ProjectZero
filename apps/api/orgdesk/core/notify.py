# SPDX-License-Identifier: AGPL-3.0-only

"""Notices to people, in Plane's inbox and by email.

    notify.register_kind("request.decided")   # when the module is imported

    notify.send(
        "request.decided", [requester.id], item_id=issue.id,
        title_key="requests.decided_title", text_key="requests.decided_text", params={"code": "IT-142"},
        open={"type": "request", "number": "IT-142"},
    )

Call `send` in the transaction that causes the notice. Each person gets the text in their own language, so `params`
holds only what every one of them may read. Nobody gets a notice about an item they may not open.
"""

from typing import NamedTuple
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from orgdesk.core import hooks, i18n, mail
from orgdesk.core.job_models import Job
from orgdesk.core.notify_models import NotifyPref
from plane.db.models import EmailNotificationLog, Issue, Notification, User, Workspace
from plane.utils.host import base_host

ENTITY = "od"
EMAIL = "notice"


class Kind(NamedTuple):
    # The person must act, so the notice cannot be switched off and its email does not wait.
    needs_action: bool
    about_item: bool
    # Nobody else may learn that there was an email, see `mail.send`.
    private: bool
    # The name of the kind in a person's preferences, under "Requests and approvals". The filter of the same name in the
    # inbox shows the kinds that have one.
    label_key: str | None


KINDS = {}


def register_kind(kind, *, needs_action=False, about_item=True, private=False, label_key=None):
    if kind in KINDS:
        raise ValueError(f"Notices of kind {kind!r} are already registered")
    KINDS[kind] = Kind(needs_action, about_item, private, label_key)


def send(kind, recipients, *, item_id=None, place=None, title_key, text_key, params=None, open=None):
    """Tell people, given by their IDs, about an item or a place such as `{"department": id}`.

    `open` says what a click opens: `{"type": "work_item" | "request" | "settings" | "item_view" |
    "personal_task" | "team", ...}`, with IDs as text. The place of an item is its project.
    """
    needs_action, about_item, private, _ = KINDS[kind]
    if about_item != (item_id is not None):
        raise ValueError(f"{kind}: name the item, or register the kind with about_item=False")
    people = list(User.objects.filter(id__in=list(recipients), is_active=True).select_related("profile"))
    if about_item:
        people = [person for person in people if hooks.call("can_open", person.id, item_id, default=False)]
    if not people:
        return
    if about_item:
        place = {"project": Issue.all_objects.values_list("project_id", flat=True).get(id=item_id)}
    place_id = _place_id(place)
    about = item_id or place_id

    workspace = Workspace.objects.get()
    link = {"address": f"/{workspace.slug}/notifications/", "label_key": "notices.open_inbox"}
    if about_item and open and open["type"] == "work_item":
        link = {"address": f"/{workspace.slug}/projects/{place_id}/issues/{item_id}/", "label_key": "notices.open_item"}
    if open and open["type"] == "request":
        link = {"address": f"/{workspace.slug}/browse/{open['number']}/", "label_key": "notices.open_request"}
    if open and open["type"] == "personal_task":
        link = {"address": f"/{workspace.slug}/{open['page']}", "label_key": "notices.open_task"}
    chosen = {}
    if not needs_action:
        chosen = {pref.user_id: pref for pref in NotifyPref.objects.filter(kind=kind, user__in=people)}

    rows = []
    with transaction.atomic():
        for person in people:
            wants = chosen.get(person.id) or NotifyPref()
            locale = i18n.locale_of(person)
            title, text = (i18n.t(key, locale, **(params or {})) for key in (title_key, text_key))
            if wants.in_app:
                rows.append(
                    Notification(
                        workspace=workspace,
                        project_id=place.get("project") if place else None,
                        receiver=person,
                        # Plane takes a sender with "mentioned" in it for a mention.
                        sender=f"in_app:{ENTITY}",
                        entity_name=ENTITY,
                        entity_identifier=about,
                        title=title,
                        data={ENTITY: {"kind": kind, "title": title, "text": text, "open": open}},
                    )
                )
            if wants.email:
                context = {
                    "user": str(person.id),
                    "item": _text(item_id),
                    "place": _text(place_id),
                    "notices": [{"title": title, "text": text}],
                    **link,
                }
                key = None if needs_action else f"notice:{person.id}:{about}"
                mail.send(person.email, EMAIL, "notice", context, locale=locale, private=private, dedupe_key=key)
        Notification.objects.bulk_create(rows)


def forget(user_id, *, place=None, item_id=None):
    """Delete what a person was told about a place or an item, and what waits to be emailed. Plane's own notices too,
    because they name the work item as well. A project includes the items in it."""
    if (place is None) == (item_id is None):
        raise ValueError("Name a place or an item")
    place_id = _place_id(place)
    rows = Notification.all_objects.filter(receiver_id=user_id)
    planes_emails = EmailNotificationLog.all_objects.filter(receiver_id=user_id, processed_at=None)
    our_emails = Job.objects.filter(
        kind="core.email",
        state__in=(Job.State.QUEUED, Job.State.FAILED),
        payload__kind=EMAIL,
        payload__context__user=str(user_id),
    )
    if item_id:
        rows = rows.filter(entity_identifier=item_id)
        planes_emails = planes_emails.filter(entity_identifier=item_id)
        our_emails = our_emails.filter(payload__context__item=str(item_id))
    else:
        if "project" in place:
            rows = rows.filter(project_id=place_id)
            items = Issue.all_objects.filter(project_id=place_id).values("id")
            planes_emails = planes_emails.filter(entity_identifier__in=items)
        else:
            rows = rows.filter(entity_name=ENTITY, entity_identifier=place_id)
            planes_emails = planes_emails.none()
        our_emails = our_emails.filter(payload__context__place=_text(place_id))
    with transaction.atomic():
        for found in (rows, planes_emails, our_emails):
            found.delete()


def mark_read(user_id, kind, *, item_id):
    """When they have done what a notice asked them to do, wherever they did it."""
    unread = Notification.objects.filter(
        receiver_id=user_id, entity_name=ENTITY, entity_identifier=item_id, read_at=None
    )
    unread.filter(data__od__kind=kind).update(read_at=timezone.now())


def _email(context):
    """What the email shows, or None if the person may no longer read it. Runs each time it is about to be sent."""
    user_id, item_id = UUID(context["user"]), context["item"]
    if not User.objects.filter(id=user_id, is_active=True).exists():
        return None
    if item_id and not hooks.call("can_open", user_id, UUID(item_id), default=False):
        return None
    notices = context["notices"]
    return {
        "title": notices[-1]["title"],
        "notices": notices,
        "several_titles": len({notice["title"] for notice in notices}) > 1,
        "url": base_host(None, is_app=True) + context["address"],
        "label_key": context["label_key"],
    }


mail.register_builder(EMAIL, _email)


def _place_id(place):
    """The whole organization, or no place at all, has no ID."""
    return None if not place or "organization" in place else next(iter(place.values()))


def _text(value):
    return None if value is None else str(value)
