# SPDX-License-Identifier: AGPL-3.0-only

"""The one place that says "an answer arrived".

    @receiver(events.answered)
    def start(sender, form, answer, **_): ...

It is sent in the transaction that saves the answer, so what a receiver does is undone with it. `answer` has nothing
that a reader of the answers may not see: of an anonymous form there is no person and no hour in it.
"""

from django.dispatch import Signal

from projectzero.forms import texts
from projectzero.forms.definition import questions

answered = Signal()


def announce(form, answer, definition, *, changed=False):
    locale = definition["language"]
    names = texts.names_in([answer])
    questioned = {
        item["id"]: {
            "title": item["title"],
            "type": item["type"],
            "value": answer.values[item["id"]],
            "text": texts.shown(item, answer.values[item["id"]], locale, names),
        }
        for item in questions(definition)
        if item["id"] in answer.values
    }
    answered.send(
        sender=type(form),
        form=form,
        changed=changed,
        answer={
            "id": str(answer.id),
            "form": str(form.id),
            "form_name": form.name,
            "person": str(answer.person_id) if answer.person_id else None,
            "day": answer.day.isoformat(),
            "score": answer.score,
            "questions": questioned,
        },
    )
