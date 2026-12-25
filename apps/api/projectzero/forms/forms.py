# SPDX-License-Identifier: AGPL-3.0-only

"""What the editors of a form do with it. Every function that changes a form runs under the lock of its row."""

from django.db import transaction

from projectzero.core import audit, i18n
from projectzero.core.errors import Conflict, Invalid
from projectzero.forms import access, definition, files, sharing
from projectzero.forms.form_models import Answered, AnswerFile, Form, new_key
from projectzero.org import audience


@transaction.atomic
def create(user, draft=None):
    draft = draft or definition.empty(i18n.locale_of(user))
    return Form.objects.create(owner=user, name=draft["title"], draft=draft, settings=sharing.START)


@transaction.atomic
def copy(source, user):
    """Questions, settings and pictures. The answers, the people and the address belong to the one that was copied."""
    locale = i18n.locale_of(user)
    draft = source.draft | {"title": i18n.t("forms.copy_of", locale, name=source.draft["title"])[:300]}
    settings = sharing.of(source) | {"opens_at": None, "closes_at": None}
    if settings["who"] == sharing.CHOSEN:
        settings["who"] = sharing.SIGNED_IN
    form = Form.objects.create(owner=user, settings=settings)
    pictures = files.copy_pictures(source, form)
    items = [
        item | {"picture": pictures.get(item["picture"])} if item.get("picture") else item for item in draft["items"]
    ]
    form.draft = draft | {"items": items}
    form.name = form.draft["title"]
    form.save()
    return form


def save_draft(form, given):
    draft = definition.clean(given)
    pictures = {item["picture"] for item in draft["items"] if item.get("picture")}
    if pictures and form.pictures.filter(id__in=pictures).count() < len(pictures):
        raise Invalid("invalid_form", {"path": "picture"}, message_key="forms.invalid_form")
    form.draft, form.name = draft, draft["title"]
    form.revision += 1


def publish(form, actor):
    settings = sharing.of(form)
    problems = definition.problems(form.draft, settings)
    if settings["who"] == sharing.CHOSEN and form.audience_id is None:
        problems.append({"item": None, "code": "no_people"})
    if problems:
        raise Invalid("not_ready", {"problems": problems}, message_key="forms.not_ready")
    if form.live is None or form.live.definition != form.draft:
        number = form.live.number + 1 if form.live else 1
        form.live = form.versions.create(number=number, definition=form.draft)
    form.state = Form.State.OPEN
    form.save()
    audit.record("form.published", actor=actor, target_id=form.id)


def switch(form, actor, *, is_open):
    if form.live is None:
        raise Conflict("not_published", message_key="forms.not_published")
    state = Form.State.OPEN if is_open else Form.State.CLOSED
    if state != form.state:
        form.state = state
        audit.record("form.opened" if is_open else "form.closed", actor=actor, target_id=form.id)


def change_settings(form, actor, given, people=None):
    """`people` are the entries of who may answer. Audiences are written, so this runs inside `changes.change`."""
    before, after = sharing.of(form), sharing.changed(form, given)
    if form.live and (wrong := definition.problems(form.live.definition, after)):
        raise Conflict("does_not_fit", {"problems": wrong}, message_key="forms.does_not_fit")
    if people is not None:
        form.audience = audience.make(people) if people else None
        audit.record("form.shared", actor=actor, target_id=form.id, after={"answers_form": _ids(people)})
    if after["who"] == sharing.CHOSEN and form.audience_id is None and form.state == Form.State.OPEN:
        raise Invalid("invalid_settings", {"fields": {"audience": "empty"}}, message_key="forms.no_people")
    form.settings = after
    names = [key for key in access.LOGGED if before[key] != after[key]]
    if names:
        audit.record(
            "form.settings_changed",
            actor=actor,
            target_id=form.id,
            before={key: before[key] for key in names},
            after={key: after[key] for key in names},
        )


def share(form, actor, edit, read):
    """Who works on the form and who reads the answers. Inside `changes.change`."""
    form.edit_audience = audience.make(edit) if edit else None
    form.read_audience = audience.make(read) if read else None
    audit.record(
        "form.shared", actor=actor, target_id=form.id, after={"edits_form": _ids(edit), "answers_of": _ids(read)}
    )


def _ids(entries):
    return [{entry["kind"]: str(entry["id"])} if "id" in entry else {"organization": True} for entry in entries]


def new_address(form):
    """The old link leads nowhere from now on."""
    form.key = new_key()


def delete(form, actor):
    audit.record("form.deleted", actor=actor, target_id=form.id, before={"rows": form.answers.count()})
    files.forget(form.pictures.all())
    files.forget(form.files.all())
    # The live version points at the form, and the form at the live version.
    form.delete()


def delete_answers(form, actor, ids=None):
    rows = form.answers.all() if ids is None else form.answers.filter(id__in=ids)
    files.forget(AnswerFile.objects.filter(answer__in=rows))
    count, _ = rows.delete()
    if ids is None:
        Answered.objects.filter(form=form).delete()
    if count:
        audit.record("form.answers_deleted", actor=actor, target_id=form.id, before={"rows": count})
    return count
