# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The step that sends a request. Whoever the flow runs as sends it, with their own permissions, and looks after it. Its
requester is whom the step names, or nobody but the automation itself. From then on it is like any other: it is
approved, assigned and told about in the same way."""

from uuid import UUID

from projectzero.auto.flow import scope, steps
from projectzero.auto.flow.people import ids_of, item_of
from projectzero.auto.flow.steps import INSIDE, Field
from projectzero.auto.flow.tasks import fitting
from projectzero.auto.registry import Bad
from projectzero.core import audit, i18n
from projectzero.core.errors import Invalid
from projectzero.items import fields
from projectzero.items.field_models import Field as Question
from projectzero.org import automation_account, people
from projectzero.req import conditions, flows, portal, service, types

KIND = "request_create"
FILES = ("file", "files")
SOURCE = "request_types"


@steps.choices_of(SOURCE)
def _choices(user_id, place, locale):
    def name(row):
        return i18n.label(row.name_en, row.name_ar, locale)

    rows = [(name(type.department), name(type.item_type), str(type.id)) for type in portal.offered_to(user_id)]
    return [{"value": id, "label": label, "group": group} for group, label, id in sorted(rows)]


def _is_open(value):
    """Whether a part of the value comes from an earlier step."""
    if isinstance(value, dict | list):
        return any(_is_open(each) for each in (value.values() if isinstance(value, dict) else value))
    return isinstance(value, str) and "{{" in value


def _type_for(user_id, params):
    """The type, if this person may send it to whom the step says."""
    id, wanted = scope.uuid_of(params["type"]), params["requester"] or []
    for_others = wanted not in ([], [{"person": str(user_id)}])
    if type := types.submittable_by(user_id, for_others).filter(id=id).select_related("current_version").first():
        return type
    if types.submittable_by(user_id, not for_others).filter(id=id).exists():
        raise Bad("not_for_others" if for_others else "only_for_others", "requester")
    raise Bad("unavailable", "type")


def _check(place, user_id, params):
    """What keeps the form from being sent, as far as it is known before the flow runs."""
    form = types.definition(_type_for(user_id, params))["form"]
    given = params["answers"] or {}
    person = next((each["person"] for each in params["requester"] or [] if isinstance(each, dict)), user_id)
    asked, _ = conditions.asked(form, given, conditions.of_requester(person))
    if _is_open(given):
        # What comes from a step can lead to other questions, so only those that everybody gets are sure to be asked.
        always = [each for each in form["sections"] if not each.get("only_when")]
        asked = [each for section in always for each in section["questions"] if not each.get("only_when")]
    rows = Question.objects.prefetch_related("options").in_bulk([each["field_id"] for each in asked])
    for question in asked:
        id, value = question["field_id"], given.get(question["field_id"])
        if value in (None, "", [], False):
            if question["required"]:
                raise Bad("needs_file", "type") if question["type"] in FILES else Bad("required", f"answers.{id}")
        elif not _is_open(value):
            try:
                options = [option["id"] for option in question["options"]]
                fields.clean(question["type"], fitting(rows[UUID(id)], value), options, question.get("config"))
            except (Bad, fields.Bad):
                raise Bad("bad_value", f"answers.{id}") from None


def _preview(ctx, params):
    locale, id = i18n.locale_of(ctx.author), scope.uuid_of(params["type"])
    label = next((each["label"] for each in _choices(ctx.author.id, ctx.place, locale) if each["value"] == str(id)), "")
    made = {"id": None, "code": None, "url": None, "title": params["title"], "type": {"id": str(id), "name": label}}
    return {"_preview": True, "request": {**flows.SAMPLE_REQUEST, **made}}


@steps.register(
    KIND,
    "requests",
    icon="send",
    effect=INSIDE,
    fields=(
        Field("type", "choice", required=True, source=SOURCE),
        Field("title", "text", required=True, templated=True),
        Field("answers", "answers", templated=True),
        Field("requester", "people", templated=True),
        steps.SHOWN_AS,
    ),
    preview=_preview,
    check=_check,
    sample={"request": flows.SAMPLE_REQUEST},
)
def send(ctx, params):
    requester, wanted = automation_account.account(), params["requester"]
    if wanted == [steps.STARTER] and not ctx.run.starter:
        wanted = []  # It started by itself this time.
    if wanted:
        ids = ids_of(ctx, wanted, item_of(ctx))
        if len(ids) != 1:
            raise Bad("one_requester" if ids else "nobody", "requester")
        requester = people.active().get(id=ids.pop())
        wanted = [{"person": str(requester.id)}]
    params = {**params, "requester": wanted}
    type = _type_for(ctx.author.id, params)
    definition = types.definition(type)
    asked = {question["field_id"]: question for question in types.questions_of(definition)}
    rows = Question.objects.prefetch_related("options").in_bulk(list(asked))
    # A question that the form no longer has is not answered. What it asks now is checked when it is sent.
    given = {id: value for id, value in (params["answers"] or {}).items() if id in asked}
    try:
        answers = {id: fitting(rows[UUID(id)], value) for id, value in given.items()}
        request = service.create_draft(ctx.author, type.id, params["title"], answers, requester)
        request = service.submit(ctx.author, request.pk)
    except Invalid as refused:
        locale, wrong = i18n.locale_of(ctx.author), refused.details.get("fields", {})
        names = [i18n.label(row["label"]["en"], row["label"]["ar"], locale) for id, row in asked.items() if id in wrong]
        raise steps.Failed("answers_refused", (", " if locale == "en" else "، ").join(names)) from None
    audit.record(
        "request.automated",
        actor=ctx.author,
        department_id=request.department_id,
        target_id=request.pk,
        rule_id=ctx.rule.id,
        private=True,
        after={"kind": "create"},
    )
    return {"request": next(iter(flows.read(ctx.author, [request.pk])), None)}
