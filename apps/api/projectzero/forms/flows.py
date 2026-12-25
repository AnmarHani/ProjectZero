# SPDX-License-Identifier: AGPL-3.0-only

"""Forms in automations: an answer starts one.

It runs as the person who published it, so it is only about forms whose answers that person may read. An anonymous form
starts nothing and is not offered, because a run says at which minute somebody answered.
"""

from django.dispatch import receiver

from projectzero.auto.flow import data, run, scope, steps, triggers
from projectzero.auto.flow.steps import Field
from projectzero.auto.registry import Bad
from projectzero.forms import access, events, sharing, texts
from projectzero.forms.definition import questions

KIND = "form_answered"
# An automation reads an answer by the title of its question.
LONGEST_KEY = 120
MOST_FORMS = 200


def _titles(definition):
    """`{ID of the question: how an automation names it}`. Two questions with one title get a number."""
    found = {}
    for item in questions(definition):
        title = plain = item["title"][:LONGEST_KEY]
        number = 1
        while title in found.values():
            number += 1
            title = f"{plain} ({number})"
        found[item["id"]] = title
    return found


def _readable(user_id):
    rows = access.visible_to(user_id).exclude(live=None).select_related("live").order_by("-updated_at", "id")
    return [form for form in rows if not sharing.of(form)["anonymous"]]


@steps.choices_of("forms")
def _choices(user_id, place, locale):
    return [
        {
            "value": str(form.id),
            "label": form.name,
            "sample": {
                "form": {"id": str(form.id), "name": form.name, "url": _address(form)},
                "answers": {title: "" for title in _titles(form.live.definition).values()},
            },
        }
        for form in _readable(user_id)[:MOST_FORMS]
    ]


def _address(form):
    return data.address(f"forms/{form.id}/")


def _check(place, user_id, params):
    wanted = scope.uuid_of(params["form"])
    form = access.visible_to(user_id).filter(id=wanted).first() if wanted else None
    if form is None:
        raise Bad("unavailable", "form")
    if sharing.of(form)["anonymous"]:
        raise Bad("anonymous_form", "form")


@receiver(events.answered)
def _started(sender, form, answer, changed, **_):
    if changed or sharing.of(form)["anonymous"]:
        return
    for rule in triggers.live(KIND):
        for id, params in triggers.nodes(rule, KIND):
            if params["form"] == str(form.id):
                about = {"event": {"form": str(form.id), "answer": answer["id"]}, "occasion": f"{answer['id']}:{id}"}
                run.begin(rule.live, id, source="event", author=rule.author, chain=triggers.chain_here(), **about)


def _load(ctx, event):
    """What the author may read of it when the run begins. In a test it is the newest answer, or empty ones."""
    form = access.visible_to(ctx.author.id).filter(id=scope.uuid_of(event.get("form"))).select_related("live").first()
    if form is None or form.live is None or sharing.of(form)["anonymous"]:
        return None
    rows = form.answers.select_related("person", "version")
    if "answer" in event:
        answer = rows.filter(id=scope.uuid_of(event["answer"])).first()
        if answer is None:
            return None
    else:
        answer = rows.order_by("-sent_at").first()
    return _told(form, answer)


def _told(form, answer):
    definition = answer.version.definition if answer else form.live.definition
    locale, titles = definition["language"], _titles(definition)
    values, names = answer.values if answer else {}, texts.names_in([answer] if answer else [])
    shown = {
        titles[item["id"]]: texts.shown(item, values.get(item["id"]), locale, names) or ""
        for item in questions(definition)
    }
    return {
        "form": {"id": str(form.id), "name": form.name, "url": _address(form)},
        "answers": shown,
        "summary": "\n".join(f"{title}: {text}" for title, text in shown.items() if text),
        "by": data.person(answer.person) if answer and answer.person else None,
        "day": answer.day.isoformat() if answer else None,
        "score": answer.score if answer else None,
    }


steps.register_trigger(
    KIND,
    icon="clipboard-list",
    fields=(Field("form", "choice", required=True, source="forms"),),
    load=_load,
    check=_check,
    example=lambda user, params, given: {"form": params["form"]},
    sample={
        "form": {"id": "", "name": "", "url": ""},
        "answers": {},
        "summary": "",
        "by": triggers.SAMPLE_PERSON,
        "day": "2027-01-10",
        "score": None,
    },
)
