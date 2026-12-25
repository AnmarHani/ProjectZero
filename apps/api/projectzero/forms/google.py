# SPDX-License-Identifier: AGPL-3.0-only

"""Forms of Google Forms: the questions at once, the answers as a job, and from then on what is new every ten minutes.

It works with the Google account of the person who takes the form over, and sees what that account may see.
"""

from uuid import uuid5

from celery import shared_task
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from projectzero.auto.flow import connections, oauth, outside
from projectzero.auto.flow.steps import Failed
from projectzero.auto.registry import Bad
from projectzero.core import audit, i18n, jobs
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.forms import definition, events, forms, from_google, quiz, sharing, values
from projectzero.forms.form_models import Answer, Form
from projectzero.forms.google_models import GoogleSource
from projectzero.items.exports import org_zone

API = "https://forms.googleapis.com/v1/forms"
JOB = "forms.google"
ACCOUNT = oauth.GOOGLE_FORMS
# An answer of ours is a megabyte at most, and so is one page of theirs.
PAGE = 100
MOST_PAGES = 1000


def state(user):
    """Whether this person can take a form over, and what is missing."""
    if outside.not_allowed():
        return {"state": "off", "account": None}
    if oauth.missing(ACCOUNT):
        return {"state": "not_set_up", "account": None}
    try:
        return {"state": "ready", "account": connections.own(user, ACCOUNT).account}
    except Bad:
        return {"state": "signed_out", "account": None}


# What the words of automations do not say well for a form.
_OUR_WORDS = {
    "refused": "forms.google_refused",
    "answered_error": "forms.google_not_found",
    "connection_needs_sign_in": "forms.google_signed_out",
    "no_connection": "forms.google_signed_out",
    "not_allowed_here": "forms.google_off",
}


def refused(bad):
    return Conflict(bad.code, message_key=_text_of(bad.code))


def _text_of(code):
    return _OUR_WORDS.get(code, f"flows.problem.{code}")


def _read(user, address):
    """`(ID, connection, what Google says)`"""
    google_id, wrong = from_google.id_in(address)
    if wrong:
        raise Invalid(wrong, message_key=f"forms.google_{wrong}")
    try:
        connection = connections.own(user, ACCOUNT)
        return google_id, connection, connections.ask(connection, "GET", f"{API}/{google_id}")
    except Bad as bad:
        raise refused(bad) from None


def _ours(body, locale):
    return from_google.read(
        body, title=i18n.t("forms.google_untitled", locale), email_title=i18n.t("forms.google_email", locale)
    )


def look(user, address):
    locale = i18n.locale_of(user)
    _, _, body = _read(user, address)
    ours, lost = _ours(body, locale)
    return {
        "title": ours["title"],
        "questions": [{"title": item["title"], "type": item["type"]} for item in ours["items"]],
        "lost": lost,
    }


def take(user, address, *, with_answers, keeps_on):
    """Our form. With answers it is closed, and they arrive a moment later."""
    google_id, connection, body = _read(user, address)
    ours, _ = _ours(body, i18n.locale_of(user))
    if not definition.questions(ours):
        raise Invalid("no_questions", message_key="forms.import_no_questions")
    with transaction.atomic():
        form = forms.create(user, ours)
        if with_answers or keeps_on:
            forms.publish(form, user)
            form.state = Form.State.CLOSED
            form.save()
            source = GoogleSource.objects.create(
                form=form,
                connection=connection,
                google_id=google_id,
                keeps_on=keeps_on,
                revision=body.get("revisionId") or "",
                taken=ours,
            )
            start(source)
        audit.record("form.imported", actor=user, target_id=form.id, after={"source": "google"})
    return form


def start(source):
    jobs.enqueue(JOB, {"source": str(source.id)}, dedupe_key=f"{JOB}:{source.id}", private=True)


def look_now(form):
    source = GoogleSource.objects.filter(form=form).first()
    if source is None:
        raise NotFound()
    start(source)


def stop(form):
    """The answers that are here stay."""
    if not GoogleSource.objects.filter(form=form).delete()[0]:
        raise NotFound()


def told(form, locale):
    """For the people who read the answers."""
    source = GoogleSource.objects.filter(form=form).first()
    return source and {
        "keeps_on": source.keeps_on,
        "checked_at": source.checked_at,
        "problem": source.problem
        and {"code": source.problem, "message": i18n.t(_text_of(source.problem), locale)}
        or None,
        "is_changed_here": form.draft != source.taken,
    }


@shared_task
def tick():
    for source in GoogleSource.objects.filter(keeps_on=True, connection__isnull=False):
        start(source)


@jobs.handler(JOB)
def _work(payload):
    source = GoogleSource.objects.select_related("connection__owner").filter(id=payload["source"]).first()
    if source is None:
        return
    if why := outside.not_allowed():
        return _end(source, why)
    if source.connection is None or not source.connection.owner.is_active:
        return _end(source, "connection_needs_sign_in")
    try:
        _keep_in_step(source)
        since = _take_answers(source)
    except Failed as failed:
        return _end(source, failed.code)
    if not source.keeps_on:
        source.delete()
        return
    _end(source, "", since=since)


def _end(source, problem, **more):
    GoogleSource.objects.filter(id=source.id).update(problem=problem, checked_at=timezone.now(), **more)


def _keep_in_step(source):
    """Questions that changed at Google change here too, unless somebody has changed the form here."""
    body = connections.ask(source.connection, "GET", f"{API}/{source.google_id}")
    revision = body.get("revisionId") or ""
    if revision == source.revision:
        return
    with transaction.atomic():
        form = Form.objects.select_for_update(of=("self",), no_key=True).get(id=source.form_id)
        ours, _ = _ours(body, source.taken["language"])
        if form.draft == source.taken and not definition.problems(ours, sharing.of(form)):
            if ours != source.taken:
                form.draft, form.name = ours, ours["title"]
                form.revision += 1
                form.live = form.versions.create(number=form.live.number + 1, definition=ours)
                form.save()
            source.taken = ours
        # Somebody may have stopped it in the meantime, so this never brings the row back.
        GoogleSource.objects.filter(id=source.id).update(taken=source.taken, revision=revision)


def _take_answers(source):
    """Every response after the newest one that we have had. Returns when the newest was sent.

    That one is not asked for again: somebody may have deleted its answer here.
    """
    first, newest, token = not source.since, source.since, None
    for _ in range(MOST_PAGES):
        query = f"pageSize={PAGE}"
        if source.since:
            # Only digits, a "T", a "Z", dots and colons: `parse_datetime` has read it before.
            query += f"&filter=timestamp%20%3E%20{source.since}"
        if token:
            query += f"&pageToken={token}"
        told = connections.ask(source.connection, "GET", f"{API}/{source.google_id}/responses?{query}")
        responses = told.get("responses") or []
        _keep(source, responses, is_first=first)
        newest = max(filter(None, [newest, *map(_sent, responses)]), key=parse_datetime, default="")
        token = told.get("nextPageToken")
        if not token:
            break
    return newest


def _sent(response):
    at = response.get("lastSubmittedTime") or response.get("createTime") or ""
    return at if parse_datetime(at) else ""


@transaction.atomic
def _keep(source, responses, *, is_first):
    """New ones are added, and those that somebody has changed at Google are changed here."""
    form = Form.objects.select_for_update(of=("self",), no_key=True).get(id=source.form_id)
    room = sharing.MOST_ANSWERS - form.answers.count()
    ids = {uuid5(source.id, response["responseId"]): response for response in responses}
    known = {answer.id: answer for answer in form.answers.filter(id__in=ids)}
    for id, response in ids.items():
        given = from_google.answers(response, form.live.definition)
        kept, _ = values.read(form.live.definition, given, people=lambda _: set(), files=lambda *_: set())
        at = parse_datetime(_sent(response) or timezone.now().isoformat())
        if not kept or (id in known and known[id].sent_at == at):
            continue
        answer = known.get(id) or Answer(id=id, form=form)
        answer.version, answer.values, answer.sent_at = form.live, kept, at
        answer.day, answer.score = at.astimezone(org_zone()).date(), quiz.score(form.live.definition, kept)
        if id not in known and room <= 0:
            continue
        room -= id not in known
        answer.save()
        # What had come before the form was taken over is no news.
        if not is_first:
            events.announce(form, answer, form.live.definition, changed=id in known)
