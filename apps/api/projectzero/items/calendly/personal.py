# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Personal Calendly connections and their independent, user-scoped reads."""

import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from projectzero.core import i18n, secrets
from projectzero.core.errors import Conflict, Invalid, Refused
from projectzero.items.calendly import client, connection, links, reading
from projectzero.items.calendly_models import CalendlyLink
from projectzero.items.meeting_models import Meeting, PersonalCalendly
from projectzero.org import people
from plane.license.utils.encryption import decrypt_data, encrypt_data

INTERVAL = timedelta(minutes=connection.INTERVAL_MINUTES)
SCOPES = ("users:read", "scheduled_events:read")
logger = logging.getLogger(__name__)


def _hosted(user_id, *, reconcile=False):
    owner = Q(owner_id=user_id)
    visible = Q(is_personal=True, owner__isnull=False) | Q(issue__isnull=False, issue__deleted_at=None)
    if reconcile:
        # Only the verified owner's feed may follow a deleted project's booking to its new URI.
        visible |= owner
    return Meeting.objects.filter(
        owner | Q(hosts__contains=[{"user_id": str(user_id)}]),
        visible,
        source_event__isnull=False,
    )


def status(user):
    row = PersonalCalendly.objects.defer("token").filter(user=user).first()
    return {
        "connected": row is not None,
        "account": row.account if row else "",
        "state": row.state if row else "off",
        "last_ok_at": row.last_ok_at if row else None,
        "problem": (row.problem or None) if row else None,
        "following": _hosted(user.id).filter(cancelled_at=None).count() if row else 0,
    }


def connect(user, token):
    """Verify personal access only. A failed replacement leaves the previous credential intact."""
    if not user.is_active or user.is_bot:
        raise Refused()
    try:
        with client.open(token) as calendly:
            me = calendly.me()
            calendly.can_read_user_events(me["uri"])
    except client.CalendlyError as error:
        problem = "scope_missing" if error.code == "not_org_admin" else error.code
        details = {"problem": problem}
        if problem == "scope_missing":
            details["scopes"] = ", ".join(error.scopes or SCOPES)
        raise Invalid("calendly_check_failed", details, message_key=f"calendly.{problem}") from None
    encrypted = encrypt_data(token)
    if not encrypted:
        raise Invalid("unreadable", message_key="calendly.unreadable")
    try:
        with transaction.atomic():
            PersonalCalendly.objects.update_or_create(
                user=user,
                defaults={
                    "uri": me["uri"],
                    "account": me["name"],
                    "token": encrypted,
                    "state": "pending",
                    "problem": "",
                    "last_try_at": None,
                    "last_ok_at": None,
                },
            )
    except IntegrityError:
        if PersonalCalendly.objects.filter(uri=me["uri"]).exclude(user=user).exists():
            raise Conflict("already_connected", message_key="calendly.already_connected") from None
        raise


def disconnect(user):
    PersonalCalendly.objects.filter(user=user).delete()


@transaction.atomic
def request_read(user):
    row = PersonalCalendly.objects.select_for_update().filter(user=user).first()
    if not row:
        raise Conflict("calendly_not_connected", message_key="calendly.not_connected")
    if row.state == "refused":
        raise Conflict(row.problem, message_key=f"calendly.{row.problem}")
    if row.state != "pending":
        row.state, row.problem, row.last_try_at = "pending", "", None
        row.save(update_fields=["state", "problem", "last_try_at", "updated_at"])


def _eligible():
    return PersonalCalendly.objects.filter(user__in=people.active()).exclude(state="refused")


def run_due(now=None):
    """Claim one connection at a time. A stopped worker's claim expires at the next interval."""
    now = now or timezone.now()
    due = _eligible().filter(Q(last_try_at=None) | Q(last_try_at__lte=now - INTERVAL))
    attempted = 0
    for pk in due.order_by("last_try_at").values_list("pk", flat=True):
        with transaction.atomic():
            row = due.select_for_update(skip_locked=True).filter(pk=pk).first()
            if not row:
                continue
            row.last_try_at, row.state = now, "pending"
            row.save(update_fields=["state", "last_try_at", "updated_at"])
        attempted += 1
        try:
            token = decrypt_data(row.token)
            if not token:
                raise client.CalendlyError("unreadable")
            with client.open(token) as calendly:
                _read(row, calendly, now)
        except client.CalendlyError as error:
            state = "refused" if error.code in ("token_refused", "unreadable") else "failing"
            result = {"state": state, "problem": error.code}
        except Exception as error:
            # A malformed booking or an application fault must not stop another person's sync or log private data.
            logger.error("Personal Calendly sync failed (%s)", type(error).__name__)
            result = {"state": "failing", "problem": "sync_failed"}
        else:
            result = {"state": "ok", "last_ok_at": now, "problem": ""}
        _current(row).update(**result, updated_at=timezone.now())
    return attempted


def _current(row):
    # Disconnect deletes the row. Replacing the token resets last_try_at and invalidates an in-flight response.
    return _eligible().filter(pk=row.pk, state="pending", last_try_at=row.last_try_at, updated_at=row.updated_at)


def _owns(row, event):
    return event and any(host["uri"] == row.uri for host in event["hosts"])


def _read(row, calendly, now):
    until = now + reading.WINDOW
    events = calendly.user_events(row.uri, now, until)
    listed = {event["uri"]: event for event in events if _owns(row, event) and now < event["starts_at"] < until}
    # Resolve reschedules before creating anything under the new URI.
    missing = _hosted(row.user_id, reconcile=True).filter(starts_at__gt=now, starts_at__lt=until, cancelled_at=None)
    deferred = False
    for meeting in missing.exclude(source_event__in=listed):
        if _reconcile(row, calendly, meeting, listed, now) == reading.WAITING:
            deferred = True
    linked = set(CalendlyLink.objects.values_list("event_type", flat=True)) if connection.is_connected() else set()
    organization = None
    for event in listed.values():
        stored = Meeting.objects.select_related("issue").filter(source_event=event["uri"]).first()
        if (not stored and deferred) or (stored and reading._deleted(stored)):
            continue
        invitees = None
        if not stored or (stored.source_updated_at, stored.source_people) != (event["updated_at"], event["people"]):
            invitees = calendly.invitees(event["uri"])
        if not stored and event["event_type"] in linked and organization is None:
            organization = calendly.me()["organization"]
        with transaction.atomic():
            if not _current(row).select_for_update().exists():
                return
            if not stored and event["event_type"] in linked:
                _project_booking(organization, event, invitees)
            _save(row, event, invitees, stored)


def _project_booking(organization, event, invitees):
    # Both readers may see a new linked booking first. Only an explicit, current organization link can
    # create a project item. A personal appointment that predates the link remains private.
    if organization != connection._locked_organization() or not secrets.is_set(connection.TOKEN):
        return
    if connection.status().get("state") in ("refused", "failing"):
        return
    link = links.locked(event["event_type"])
    if link:
        reading._create(event, invitees, link)


def _reconcile(row, calendly, meeting, listed, now):
    try:
        old = calendly.event(meeting.source_event, personal=True)
    except client.CalendlyError as error:
        # Accounts can change. A former host may no longer be allowed to see an older booking.
        if error.status == 404 or error.code == "not_org_admin":
            return
        raise
    if not _owns(row, old) or old["active"]:
        return
    new, pending = reading.follow_moves(calendly, old, listed, owns=lambda event: _owns(row, event))
    invitees = reading.move_invitees(calendly, meeting, new, pending)
    with transaction.atomic():
        if not _current(row).select_for_update().exists():
            return
        if not Meeting.objects.select_for_update().filter(pk=meeting.pk, source_event=old["uri"]).exists():
            return
        if pending:
            return reading.remember_move(meeting.pk, old, new)
        if new.get("active", True):
            return reading._move(meeting.pk, old, new, now, invitees, owner_id=row.user_id)
        return reading._cancel(meeting.pk, new["cancellation"], now, expected=old["uri"])


def _save(row, event, invitees, stored):
    locked = Meeting.objects.select_for_update()
    if stored:
        # A concurrent read may have moved this meeting while we waited for the invitees.
        meeting = locked.filter(pk=stored.pk, source_event=event["uri"]).first()
        if not meeting:
            return
    else:
        # The unique booking URI arbitrates simultaneous imports by cohosts or the organization.
        meeting, _ = locked.get_or_create(
            source_event=event["uri"],
            defaults={
                "starts_at": event["starts_at"],
                "ends_at": event["ends_at"],
                "source_type": event["event_type"],
                "is_personal": True,
                "owner_id": row.user_id,
            },
        )
    if reading._deleted(meeting) or (not meeting.is_personal and meeting.issue.archived_at is not None):
        return
    if meeting.source_updated_at and event["updated_at"] and meeting.source_updated_at > event["updated_at"]:
        return
    hosts, _ = reading._hosts(event["hosts"], None)
    if str(meeting.owner_id) not in {host["user_id"] for host in hosts}:
        meeting.owner_id = row.user_id
        meeting.save(update_fields=["owner", "updated_at"])
    if not meeting.is_personal:
        reading.apply_project(meeting.pk, event, invitees)
        return
    values = {
        **reading._kept(event),
        "title": event["name"] or i18n.t("meetings.type", i18n.locale_of(row.user)),
        "hosts": hosts,
    }
    if invitees is not None:
        participants, more = reading._people(invitees, event)
        values.update(
            people=participants,
            more_people=more,
            source_updated_at=event["updated_at"],
            source_people=event["people"],
        )
    if any(getattr(meeting, key) != value for key, value in values.items()):
        Meeting.objects.filter(pk=meeting.pk).update(**values, updated_at=timezone.now())
