# SPDX-License-Identifier: AGPL-3.0-only

"""What a person who answers gets and sends. The form is locked while an answer is saved, so that neither the highest
number of answers nor the one answer of a person is passed by two that arrive together."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from projectzero.core import brand_colour, branding
from projectzero.core.errors import Conflict, Invalid, NotFound, PzError
from projectzero.forms import definition, events, files, proof, quiz, sharing, summary, values
from projectzero.forms.form_models import Answer, AnswerFile
from projectzero.items.exports import org_zone
from projectzero.org import people

# Files of one person for one form that belong to no answer yet.
MOST_UNSENT = 20
# How long somebody who had the form open may still send what they saw after it was changed.
GRACE = timedelta(days=1)
MOST_SIZE = 1024 * 1024


def page(key, user):
    """All that the page of a form knows."""
    form = sharing.find(key, user)
    settings = sharing.of(form)
    phase = sharing.phase(form)
    mine = _mine(form, user)
    may_change = mine and _may_change(form, settings, mine, phase)
    if phase != "open" and not (may_change or (mine and mine.score is not None and form.results_shown)):
        return _closed(settings)
    if mine is None and settings["once"] and settings["anonymous"] and sharing.has_answered(form, user):
        return {
            "state": "answered",
            "title": form.live.definition["title"],
            "language": _language(form),
            **look(form.live.definition),
        }
    if mine and (settings["once"] or form.results_shown):
        return _again(form, settings, mine, may_change)
    return {"state": "open", **_open(form, settings, user)}


def _closed(settings):
    if not settings["closed_text"]:
        raise NotFound()
    return {"state": "closed", "text": settings["closed_text"]}


def _open(form, settings, user):
    keeps = _keeps(settings, user)
    return {
        "form": definition.shown_to_all(form.live.definition),
        "version": form.live.number,
        **look(form.live.definition),
        "keeps": keeps,
        "name": user.display_name if keeps == "name" else None,
        "once": settings["once"],
        "may_change": settings["change"] and form.live.definition["quiz"] != "at_once",
        "copy_to": user.email if settings["copy"] and user.is_authenticated else None,
        "needs_proof": not user.is_authenticated,
    }


def _sees_result(form, mine):
    return mine.score is not None and (form.results_shown or form.live.definition["quiz"] == "at_once")


def _may_change(form, settings, mine, phase):
    """A full form takes no new answers, and this is none. Whoever has seen what is right changes nothing any more."""
    return settings["change"] and phase in ("open", "full") and not _sees_result(form, mine)


def _again(form, settings, mine, may_change):
    """Somebody who has answered comes back."""
    told = {
        "state": "answered",
        "title": form.live.definition["title"],
        "language": _language(form),
        **look(form.live.definition),
    }
    if _sees_result(form, mine):
        told["result"] = _result(mine)
    if may_change:
        told |= _open(form, settings, mine.person)
        known = {row.id: row.name for row in mine.files.all()}
        told |= {"mine": mine.values, "files": {str(id): name for id, name in known.items()}}
    return told


def _mine(form, user):
    """The latest answer of this person that has their name."""
    if not user.is_authenticated:
        return None
    rows = form.answers.filter(person=user).select_related("version", "person").order_by("-sent_at")
    return rows.first()


def _language(form):
    return form.live.definition["language"]


def look(shown):
    """Its own colour, or None for the organization's, and what follows from it."""
    color = shown["color"]
    return {"color": color, "tokens": brand_colour.tokens(color) if color else branding.current().tokens}


def _keeps(settings, user):
    """What the form says is kept of the person, and nothing else is."""
    if settings["anonymous"]:
        return "that_you_answered" if settings["once"] else "nothing"
    return "name" if user.is_authenticated else "no_name"


def _result(answer):
    """The questions with their titles, because an answer may be older than the form."""
    found = quiz.result(answer.version.definition, answer.values)
    items = [
        item for item in definition.shown_to_all(answer.version.definition)["items"] if item["id"] in found["questions"]
    ]
    return found | {"items": items, "values": {item["id"]: answer.values.get(item["id"]) for item in items}}


def send(key, user, address, body):
    """Save an answer. Returns what the person sees at the end."""
    with transaction.atomic():
        form = sharing.find(key, user, lock=True)
        settings = sharing.of(form)
        if sharing.phase(form) != "open":
            raise PzError("closed", 409, message_key="forms.closed")
        if settings["once"] and sharing.has_answered(form, user):
            raise Conflict("answered_before", message_key="forms.answered_before")
        if body["keeps"] != _keeps(settings, user):
            # Nothing is kept of a person but what the page has told them.
            raise Conflict("form_changed", message_key="forms.form_changed")
        solved = _solved(form, user, body)
        version = _version(form, body["version"])
        kept = _read(form, version, user, body["values"])
        named = user.is_authenticated and not settings["anonymous"]
        if named or not user.is_authenticated:
            # Of a person who answers without a name, not even this is noted.
            proof.count(form.id, address, user.id if named else None)
        if solved:
            proof.spend(solved)
        now = timezone.now()
        answer = Answer(
            form=form,
            version=version,
            person=user if named else None,
            anonymous=settings["anonymous"],
            held=settings["anonymous"],
            values=kept,
            score=quiz.score(version.definition, kept),
            day=now.astimezone(org_zone()).date(),
            sent_at=None if settings["anonymous"] else now,
            seconds=None if settings["anonymous"] else body.get("seconds"),
        )
        answer.save(force_insert=True)
        _take_files(form, answer, user)
        if settings["anonymous"]:
            summary.let_go(form)
            if settings["once"]:
                sharing.note_answered(form, user)
        events.announce(form, answer, version.definition)
        copied = _copy(form, answer, user, settings, body)
    return _end(form, answer, settings, copied)


def change(key, user, body):
    with transaction.atomic():
        form = sharing.find(key, user, lock=True)
        settings = sharing.of(form)
        mine = _mine(form, user)
        if mine is None or not settings["change"]:
            raise NotFound()
        phase = sharing.phase(form)
        if phase not in ("open", "full"):
            raise PzError("closed", 409, message_key="forms.closed")
        if not _may_change(form, settings, mine, phase):
            raise Conflict("result_seen", message_key="forms.result_seen")
        version = _version(form, body["version"])
        mine.values = _read(form, version, user, body["values"], mine)
        mine.version, mine.score, mine.changed_at = version, quiz.score(version.definition, mine.values), timezone.now()
        mine.save()
        _take_files(form, mine, user)
        events.announce(form, mine, version.definition, changed=True)
        copied = _copy(form, mine, user, settings, body)
    return _end(form, mine, settings, copied)


def _solved(form, user, body):
    # No person fills in a field that nobody can see.
    if body.get("fax"):
        raise proof.refused()
    return None if user.is_authenticated else proof.check(form.id, body.get("proof"))


def _version(form, number):
    """The live version, or the one before it for a day, because somebody may have begun with it."""
    if number == form.live.number:
        return form.live
    if number == form.live.number - 1 and form.live.created_at > timezone.now() - GRACE:
        return form.versions.get(number=number)
    raise Conflict("form_changed", message_key="forms.form_changed")


def _read(form, version, user, given, mine=None):
    def known(ids):
        return {str(id) for id in people.active().filter(id__in=ids).values_list("id", flat=True)}

    def sent(question, ids):
        if not user.is_authenticated:
            return set()
        rows = AnswerFile.objects.filter(id__in=ids, form=form, question=question, person=user)
        return {str(row.id) for row in rows if row.answer_id is None or (mine and row.answer_id == mine.id)}

    kept, wrong = values.read(version.definition, given, people=known, files=sent)
    if wrong:
        raise Invalid("invalid_answers", {"questions": wrong}, message_key="forms.invalid_answers")
    if not kept:
        raise Invalid("no_answers", message_key="forms.no_answers")
    if sum(len(str(value)) for value in kept.values()) > MOST_SIZE:
        raise Invalid("too_much", message_key="forms.too_much")
    return kept


def _take_files(form, answer, user):
    """The files that this answer names belong to it from now on, and those it does not name any more are deleted."""
    named = {
        id
        for item in answer.version.definition["items"]
        if item["type"] == "file"
        for id in answer.values.get(item["id"], ())
    }
    if named:
        AnswerFile.objects.filter(id__in=named, form=form, person=user).update(answer=answer)
    files.forget(answer.files.exclude(id__in=named))


def _copy(form, answer, user, settings, body):
    from projectzero.forms import notices  # It listens to this module's events.

    if not (settings["copy"] and body.get("copy") and answer.person_id):
        return False
    notices.send_copy(answer, user)
    return True


def _end(form, answer, settings, copied):
    end = answer.version.definition["end"]
    told = {"text": end["text"], "url": end["url"], "copied": copied, "may_change": settings["change"]}
    if answer.version.definition["quiz"] == "at_once":
        told |= {"result": _result(answer), "may_change": False}
    return told


def _fills_in(form, user):
    """Whether this person can have the questions in front of them."""
    phase = sharing.phase(form)
    if phase == "open":
        return True
    mine = _mine(form, user)
    return bool(mine and _may_change(form, sharing.of(form), mine, phase))


def question_for_file(key, user, question):
    """`(form, question)` that this person may add a file to."""
    form = sharing.find(key, user)
    if not user.is_authenticated or sharing.of(form)["anonymous"] or not _fills_in(form, user):
        raise NotFound()
    if AnswerFile.objects.filter(form=form, person=user, answer=None).count() >= MOST_UNSENT:
        raise Conflict("too_many_files", message_key="forms.too_many_files")
    for item in form.live.definition["items"]:
        if item["id"] == question and item["type"] == "file":
            return form, item
    raise NotFound()


def picture(key, user, picture_id):
    """Only one that stands in what this person can see."""
    form = sharing.find(key, user)
    if str(picture_id) not in {item.get("picture") for item in form.live.definition["items"]} or not _fills_in(
        form, user
    ):
        raise NotFound()
    return form.pictures.select_related("asset").get(id=picture_id)
