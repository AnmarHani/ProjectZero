# SPDX-License-Identifier: AGPL-3.0-only

"""What people are told about a form: an invitation, a reminder, a result, a copy of what they sent, and to its owner
how many answers came. None of them holds an answer of somebody else."""

from datetime import timedelta
from uuid import UUID

from django.db.models import Count
from django.dispatch import receiver
from django.utils import timezone

from projectzero.core import i18n, mail, notify
from projectzero.core.errors import Conflict, Invalid
from projectzero.forms import events, sharing, texts
from projectzero.forms.definition import questions
from projectzero.forms.form_models import Answer, Form
from projectzero.org import audience, people
from plane.db.models import User

INVITED, REMINDED, RESULT = "forms.invited", "forms.reminded", "forms.result"
ANSWERED, DAILY = "forms.answered", "forms.daily"
COPY = "forms.copy"


def _not_answered(user_id, ids):
    """The forms that still take an answer from the person, who has not sent one."""
    user = User.objects.get(id=user_id)
    forms = Form.objects.filter(id__in=ids)
    return {
        str(form.id)
        for form in forms
        if sharing.phase(form) == "open" and sharing.may_answer(form, user) and not sharing.has_answered(form, user)
    }


for _kind in (INVITED, REMINDED):
    notify.register_kind(_kind, about_item=False, waits=_not_answered)
for _kind in (RESULT, ANSWERED, DAILY):
    notify.register_kind(_kind, about_item=False)


def _to_answer(form):
    return {"type": "form", "page": f"f/{form.key}/"}


def _to_answers(form):
    return {"type": "form_answers", "page": f"forms/{form.id}/?tab=answers"}


def _able(form):
    """The active people who may answer it."""
    if sharing.of(form)["who"] == sharing.CHOSEN:
        return audience.members(form.audience_id)
    return set(people.active().values_list("id", flat=True))


def invite(form, sender, entries, message):
    """Inside `changes.change`. `entries` are left out for everybody who was chosen."""
    if sharing.phase(form) != "open":
        raise Conflict("not_open", message_key="forms.not_open")
    chosen = sharing.of(form)["who"] == sharing.CHOSEN
    if not entries and not chosen:
        raise Invalid("invalid_settings", {"fields": {"to": "empty"}}, message_key="forms.no_people")
    asked = audience.make(entries) if entries else form.audience
    form.invited = _together(form.invited, asked)
    found = (audience.members(asked) & _able(form)) - {sender.id}
    _tell(INVITED, form, found, sender=sender.display_name, message=message)
    return len(found)


def _together(before, now):
    if before is None or before == now:
        return now
    lines = [
        {"kind": entry.kind, "id": entry.user_id or entry.team_id or entry.department_id}
        for entry in [*before.entries.all(), *now.entries.all()]
    ]
    return audience.make(lines)


def not_yet(form):
    """Who was asked and has not answered. Nobody can say that of an anonymous form."""
    asked = form.audience if sharing.of(form)["who"] == sharing.CHOSEN else form.invited
    if asked is None or sharing.of(form)["anonymous"]:
        return set()
    return (audience.members(asked) & _able(form)) - set(form.answers.values_list("person", flat=True))


def remind(form, sender):
    if sharing.of(form)["anonymous"]:
        raise Conflict("anonymous", message_key="forms.remind_anonymous")
    if sharing.phase(form) != "open":
        raise Conflict("not_open", message_key="forms.not_open")
    if form.reminded_at and form.reminded_at > timezone.now() - timedelta(days=1):
        raise Conflict("reminded_today", message_key="forms.reminded_today")
    found = not_yet(form) - {sender.id}
    form.reminded_at = timezone.now()
    _tell(REMINDED, form, found, sender=sender.display_name)
    return len(found)


def show_results(form):
    """The points of a quiz, to those who have a name."""
    _tell(RESULT, form, form.answers.exclude(person=None).values_list("person", flat=True))


def _tell(kind, form, recipients, *, message="", **params):
    name, settings = kind.partition(".")[2], sharing.of(form)
    notify.send(
        kind,
        recipients,
        title_key=f"forms.{name}_title",
        text_key=f"forms.{name}_with_text" if message else f"forms.{name}_text",
        params={"name": form.name, "message": message, **params},
        place={"form": form.id},
        open=_to_answer(form),
        # Of an anonymous form that takes several answers from each person, nobody knows who answered.
        until_done=not settings["anonymous"] or settings["once"],
    )


@receiver(events.answered)
def _to_the_owner(sender, form, answer, changed, **_):
    if changed or sharing.of(form)["notify"] != "each" or form.owner_id is None:
        return
    if answer["person"] == str(form.owner_id):
        return
    notify.send(
        ANSWERED,
        [form.owner_id],
        title_key="forms.answered_title",
        text_key="forms.answered_text",
        params={"name": form.name, "count": form.answers.count()},
        place={"form": form.id},
        open=_to_answers(form),
    )


def daily(day):
    """What came on this day, once for each form. A second run finds nothing to tell."""
    waiting = Form.objects.filter(answers__day=day, owner__is_active=True, settings__notify="daily").exclude(
        told_on__gte=day
    )
    for form in waiting.annotate(count=Count("answers")):
        notify.send(
            DAILY,
            [form.owner_id],
            title_key="forms.daily_title",
            text_key="forms.daily_text",
            params={"name": form.name, "count": form.count},
            place={"form": form.id},
            open=_to_answers(form),
        )
        Form.objects.filter(id=form.id).update(told_on=day)


def send_copy(answer, person):
    """The email holds only the ID while it waits. What was answered is read when it leaves."""
    mail.send(person.email, COPY, "form_copy", {"answer": str(answer.id)}, locale=i18n.locale_of(person), private=True)


def _copy_of(context):
    answer = Answer.objects.select_related("version", "form", "person").filter(id=UUID(context["answer"])).first()
    if answer is None or answer.person is None or not User.objects.filter(id=answer.person_id, is_active=True).exists():
        return None
    definition, names = answer.version.definition, texts.names_in([answer])
    return {
        "title": definition["title"],
        "language": definition["language"],
        "lines": [
            {
                "title": item["title"],
                "text": texts.shown(item, answer.values[item["id"]], definition["language"], names),
            }
            for item in questions(definition)
            if item["id"] in answer.values
        ],
    }


mail.register_builder(COPY, _copy_of)
