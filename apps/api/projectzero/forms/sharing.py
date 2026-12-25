# SPDX-License-Identifier: AGPL-3.0-only

"""Who may answer a form, when, and what is kept of them.

To somebody who may not answer, a form that is closed, unknown, a draft or not theirs looks the same: it does not
exist. The one exception is the text that its owner wrote for a closed form.
"""

from datetime import UTC, datetime

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.forms.form_models import Answered, Form, OrgForms
from projectzero.org import audience

MOST_ANSWERS = 100_000
ANYBODY, SIGNED_IN, CHOSEN = "anybody", "signed_in", "chosen"
START = {
    "who": SIGNED_IN,
    # Nothing about the person is kept, not even for admins.
    "anonymous": False,
    "once": False,
    "change": False,
    "opens_at": None,
    "closes_at": None,
    "most": None,
    "closed_text": "",
    "copy": False,
    "notify": "daily",
}


class Moment(serializers.DateTimeField):
    def to_internal_value(self, value):
        return super().to_internal_value(value).astimezone(UTC).isoformat()


class Settings(serializers.Serializer):
    who = serializers.ChoiceField([ANYBODY, SIGNED_IN, CHOSEN], required=False)
    anonymous = serializers.BooleanField(required=False)
    once = serializers.BooleanField(required=False)
    change = serializers.BooleanField(required=False)
    opens_at = Moment(required=False, allow_null=True)
    closes_at = Moment(required=False, allow_null=True)
    most = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=MOST_ANSWERS)
    closed_text = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    copy = serializers.BooleanField(required=False)
    notify = serializers.ChoiceField(["off", "each", "daily"], required=False)


def of(form):
    return START | form.settings


def changed(form, given):
    """The settings with these changes. What no longer fits is switched off with them, because one choice rules out
    another: whoever is not known cannot be held to one answer, change it or get a copy."""
    values = of(form) | given
    if values["who"] == ANYBODY:
        if "who" in given and not OrgForms.get().public_forms:
            raise Conflict("no_public_forms", message_key="forms.no_public_forms")
        values |= {"once": False, "change": False}
    if values["anonymous"]:
        values |= {"change": False, "copy": False}
        if values["notify"] == "each":
            # A notice at the very minute would tell when somebody answered.
            values["notify"] = "daily"
    if values["change"]:
        values["once"] = True
    if values["anonymous"] != of(form)["anonymous"] and form.answers.exists():
        raise Conflict("has_answers", message_key="forms.anonymous_with_answers")
    if values["anonymous"] and hasattr(form, "google"):
        raise Conflict("google_not_anonymous", message_key="forms.google_not_anonymous")
    if values["opens_at"] and values["closes_at"] and values["opens_at"] >= values["closes_at"]:
        raise Invalid("invalid_settings", {"fields": {"closes_at": "before_opening"}}, message_key="forms.closes_first")
    return values


def is_public(settings):
    return settings["who"] == ANYBODY and OrgForms.get().public_forms


def phase(form, count=None):
    """ "draft", "early", "open", "late", "full" or "closed"."""
    if form.state != Form.State.OPEN:
        return form.state
    settings, now = of(form), timezone.now()
    if settings["opens_at"] and now < _moment(settings["opens_at"]):
        return "early"
    if settings["closes_at"] and now >= _moment(settings["closes_at"]):
        return "late"
    count = form.answers.count() if count is None else count
    return "full" if count >= (settings["most"] or MOST_ANSWERS) else "open"


def _moment(text) -> datetime:
    return parse_datetime(text)


def may_answer(form, user):
    settings = of(form)
    if is_public(settings):
        return True
    if not user.is_authenticated:
        return False
    return settings["who"] != CHOSEN or form.audience_id in audience.audiences_of(user.id)


def find(key, user, *, lock=False):
    """The published form behind a public address, or nothing at all."""
    # Whoever waits for a lock gets the new form with the version that was live before, so that one is read afterwards.
    rows = Form.objects.select_for_update(of=("self",), no_key=True) if lock else Form.objects.select_related("live")
    form = rows.filter(key=key).exclude(live=None).exclude(state=Form.State.DRAFT).first()
    if form is None or not may_answer(form, user):
        raise NotFound()
    return form


def has_answered(form, user):
    """Whether this person did, as far as anybody can know."""
    if not user.is_authenticated:
        return False
    if of(form)["anonymous"]:
        kept = Answered.objects.filter(form=form).values_list("people", flat=True).first()
        return str(user.id) in (kept or ())
    return form.answers.filter(person=user).exists()


def note_answered(form, user):
    """Inside the lock on the form."""
    row, _ = Answered.objects.get_or_create(form=form)
    row.people = sorted({*row.people, str(user.id)})
    row.save(update_fields=["people"])
