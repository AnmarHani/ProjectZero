# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What automations ask people. Only those who were asked learn that there is a question, and they do not learn which
automation asks: its name is for those who manage it."""

from django.db import transaction
from django.utils import timezone

from projectzero.auto.flow import run, values
from projectzero.auto.flow.people import decided
from projectzero.auto.flow_models import Approval, FlowRun
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.core.notify import ENTITY
from projectzero.org import automation_account
from plane.db.models import Notification


def of(user):
    """The open questions that wait for this person."""
    rows = Approval.objects.filter(people__contains=[str(user.id)], closed_at=None)
    rows = rows.exclude(answers__has_key=str(user.id)).select_related("step__run__author")
    return [show(row, user) for row in rows.order_by("created_at", "id")]


def one(user, id):
    rows = Approval.objects.select_related("step__run__author")
    row = rows.filter(id=id, people__contains=[str(user.id)]).first()
    if not row:
        raise NotFound()
    return row


def show(row, user):
    asker = row.step.run.shown((row.step.input or {}).get("shown_as"))
    return {
        "id": row.id,
        "title": row.title,
        "text": row.text,
        "need": row.need,
        "asked": len(row.people),
        "by": {"id": asker.id, "display_name": automation_account.called(asker)},
        "asked_at": row.created_at,
        "due_at": row.step.due_at,
        "answer": row.answers.get(str(user.id)),
        "closed": row.closed_at is not None,
    }


@transaction.atomic
def answer(user, id, given):
    row = one(user, id)
    # The run first, as its worker does, so that the time cannot run out in between.
    flow_run = FlowRun.objects.select_for_update().get(id=row.step.run_id)
    row.refresh_from_db(fields=["answers", "closed_at"])
    if not isinstance(given, dict) or not isinstance(given.get("approve"), bool):
        raise Invalid("invalid_answer", message_key="flows.invalid_answer")
    note = given.get("note") or ""
    if not isinstance(note, str) or len(note) > 2000:
        raise Invalid("note_too_long", message_key="flows.note_too_long")
    if row.closed_at or str(user.id) in row.answers or not flow_run.is_open:
        raise Conflict("already_answered", message_key="flows.already_answered")
    now = timezone.now()
    mine = {"approve": given["approve"], "note": values.storable(note.strip()), "at": now.isoformat()}
    row.answers = {**row.answers, str(user.id): mine}
    done = [str(user.id)]
    if decided(row):
        row.closed_at, done = now, row.people
        for token in flow_run.tokens:
            if token.get("step") == str(row.step_id):
                token["due"] = now.isoformat()
        flow_run.save(update_fields=["tokens", "updated_at"])
        run.wake(flow_run.id)
    row.save(update_fields=["answers", "closed_at", "updated_at"])
    # Nobody has to act on the notice any more.
    notices = Notification.objects.filter(receiver_id__in=done, entity_name=ENTITY, read_at=None)
    notices.filter(data__pz__open__id=str(row.id)).update(read_at=now)
    return row
