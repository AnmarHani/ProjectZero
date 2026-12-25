# SPDX-License-Identifier: AGPL-3.0-only

"""Custom fields as managers define them, for the organization, a department or a project.

The questions of a request type are fields too. Only the form builder writes those (`fields.sync_questions`). Whether
the caller may manage the fields of the place is asked by the view.
"""

import re
from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from projectzero.core import audit, by_token, i18n, jobs
from projectzero.core.errors import Conflict, Invalid, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import CATALOGUE, DEPARTMENT, ORGANIZATION, PROJECT
from projectzero.items import field_files, fields, formulas, values
from projectzero.items.field_access import open_to, with_details
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import changes
from projectzero.org.access import limits, machines
from projectzero.org.models import Role

KEPT_HIDDEN = timedelta(days=30)
MOST_OPTIONS = 200
LONGEST_NAME, LONGEST_HELP = 255, 2000
WITH_OPTIONS = ("dropdown", "labels")
ROLES = ("view_roles", "edit_roles")

# `parts` names what changed and says nothing of what it was.
for _action in ("created", "changed", "hidden", "restored", "purged"):
    audit.register_action(f"field.{_action}", "field", keys=("parts",))


@transaction.atomic
def create(user, place, given):
    """`given` is the body of `POST /api/pz/fields/`. What is missing in it is empty."""
    may_open = _names_roles(given)
    [(place_type, id)] = place.items()
    field = Field(scope_type=place_type, **({} if place_type == ORGANIZATION else {f"{place_type}_id": id}))
    _write(field, {"name": {"en": "", "ar": ""}, **given}, user)
    if may_open:
        machines.check_limits(user, field.place, (set(), set()), open_to(field))
    _record("field.created", field, user)
    return field


@transaction.atomic
def update(user, field, given):
    """What is not given stays as it is, and the place never changes. The type does only when that loses no value."""
    may_open = _names_roles(given)
    field = _locked(field)
    before, was_open_to = _state(field), open_to(field)
    _write(field, given, user)
    field = _locked(field)
    if may_open:
        machines.check_limits(user, field.place, was_open_to, open_to(field))
    if parts := [part for part, now in _state(field).items() if now != before[part]]:
        _record("field.changed", field, user, after={"parts": parts})
    if "field_type" in parts or ("config" in parts and field.type not in fields.COMPUTED):
        formulas.after_change(field)
    return field


def _names_roles(given):
    """Whether it says which roles see the field. That opens the field to all who have them, so no token does it, and
    from here on nobody's roles change."""
    if not given.keys() & set(ROLES):
        return False
    if by_token.current():
        raise Refused("own_access", message_key="tokens.own_access")
    changes.wait_for_others()
    return True


@transaction.atomic
def hide(user, field, *, confirmed=False):
    """Deleted for everybody at once, and for good after 30 days."""
    field = _locked(field)
    if field.hidden_at:
        return field
    if not confirmed and (count := values.count_items(field.id)):
        raise Conflict("field_has_values", {"count": count}, message_key="field_defs.field_has_values")
    field.hidden_at = timezone.now()
    field.purge_at = field.hidden_at + KEPT_HIDDEN
    field.save(update_fields=["hidden_at", "purge_at", "updated_at"])
    _purge_later(field)
    formulas.after_change(field)
    _record("field.hidden", field, user)
    return field


@transaction.atomic
def restore(user, field):
    field = _locked(field)
    if not field.hidden_at:
        raise Conflict("not_hidden", message_key="field_defs.not_hidden")
    field.hidden_at = field.purge_at = None
    field.save(update_fields=["hidden_at", "purge_at", "updated_at"])
    formulas.after_change(field)
    _record("field.restored", field, user)
    return field


@jobs.handler("items.purge_field")
@transaction.atomic
def purge(payload):
    """Its options and values go with it."""
    field = Field.objects.select_for_update().filter(id=payload["field_id"], hidden_at__isnull=False).first()
    if field is None:
        return
    if field.purge_at > timezone.now():
        # It was restored and deleted again, and the job of the first time was still waiting.
        _purge_later(field)
        return
    _record("field.purged", field, None)
    # Its values go too, and a file that only a limited field held would be an ordinary attachment again.
    files = field_files.limited(values.files_held(fields=[field.id]))
    field.delete()
    field_files.let_go(files)


def _purge_later(field):
    jobs.enqueue(
        "items.purge_field", {"field_id": str(field.id)}, run_at=field.purge_at, dedupe_key=f"purge_field:{field.id}"
    )


def _locked(field):
    """As it is now. Two changes of one field take turns."""
    # `no_key=True` keeps the lock from deadlocking with FK checks when two formulas save concurrently.
    field = get_object_or_404(with_details(Field.objects.select_for_update(of=("self",), no_key=True)), id=field.id)
    if field.scope_type == Field.Scope.TYPE:
        raise Conflict("field_of_a_form", message_key="field_defs.field_of_a_form")
    return field


def _state(field):
    """What a person can change, to find out what they did change."""
    roles = field.roles.all()
    return {
        "name": (field.name_en, field.name_ar),
        "help": (field.help_en, field.help_ar),
        "field_type": field.type,
        "required": field.required,
        "default": field.default,
        "config": field.config,
        "options": [(each.id, each.name_en, each.name_ar, each.color, each.archived) for each in field.options.all()],
        "view_roles": {row.role_id for row in roles if row.can_view},
        "edit_roles": {row.role_id for row in roles if row.can_edit},
    }


def _write(field, given, user):
    """Check everything, so that all that is wrong is said at once, and save it."""
    old_type, wrong, problems, checked = field.type, {}, [], None

    def check(key, fn, *args):
        try:
            return fn(*args)
        except fields.Bad as bad:
            wrong[key] = bad.code

    field.type = given.get("type", old_type)
    if field.type not in fields.ALL_TYPES:
        raise _invalid({"type": "unsupported_type"})
    if old_type and not fields.can_convert(old_type, field.type) and (count := values.count_items(field.id)):
        raise Conflict("type_change_loses_values", {"count": count}, message_key="field_defs.type_change_loses_values")

    if "name" in given:
        check("name", _check_texts, given["name"], LONGEST_NAME)
        field.name_en, field.name_ar = given["name"]["en"], given["name"]["ar"]
    if "help" in given:
        if max(map(len, given["help"].values())) > LONGEST_HELP:
            wrong["help"] = "too_long"
        field.help_en, field.help_ar = given["help"]["en"], given["help"]["ar"]
    field.required = given.get("required", field.required)
    if field.type in fields.COMPUTED:
        # Nobody fills in what is calculated.
        field.required = False
        checked, problems = _formula(field, given.get("config") or {}, old_type, user, wrong)
    else:
        field.config = check("config", _config, field, given.get("config") or {}) or {}
    options = check("options", _options, field, given.get("options")) or []
    default = given["default"] if "default" in given else _kept_default(field, old_type)
    if "options" not in wrong:
        field.default = check("default", _default, field, default, options)
    roles = {key: check(key, _roles, field, given[key]) for key in ROLES if key in given}
    if wrong:
        raise _invalid(wrong, problems)

    field.save()
    if checked:
        formulas.save(field, checked)
    elif old_type in fields.COMPUTED and field.type not in fields.COMPUTED:
        formulas.forget(field)
    FieldOption.objects.bulk_create(
        options,
        update_conflicts=True,
        unique_fields=["id"],
        update_fields=["name_en", "name_ar", "color", "position", "archived", "updated_at"],
    )
    if roles:
        _save_roles(field, roles)


def _invalid(wrong, problems=()):
    details = {"fields": wrong}
    if problems:
        # Where each one is in the formula, so that the editor can mark it.
        details["problems"] = [problem.as_json(i18n.current_locale()) for problem in problems]
    return Invalid("invalid_field", details, message_key="field_defs.invalid_field")


def _check_texts(texts, longest):
    if not any(texts.values()):
        raise fields.Bad("no_name")
    if max(map(len, texts.values())) > longest:
        raise fields.Bad("too_long")


def _config(field, given):
    if field.type != "money":
        return {}
    currency = given.get("currency") or field.config.get("currency") or OrgSettings.get().currency
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise fields.Bad("not_a_currency")
    return {"currency": currency}


def _formula(field, given, old_type, user, wrong):
    """`(checked, problems)` for the formula of a formula field. One that is not given again stays as it was saved,
    because the names in its text may have changed since."""
    source = given.get("source")
    if source is None and old_type in fields.COMPUTED:
        return None, []
    if field.scope_type not in (Field.Scope.ORGANIZATION, Field.Scope.PROJECT):
        # The questions of a department's requests are answered by people.
        wrong["type"] = "formula_not_here"
        return None, []
    if not (source or "").strip():
        wrong["config"] = "no_formula"
        return None, []
    config, checked, problems = formulas.prepare(user.id, field, source)
    if problems:
        wrong["config"] = "formula_problems"
        return None, problems
    field.config = config
    return checked, []


def _options(field, given):
    """All of them as they will be. One that is left out is archived, so that older values stay readable. It never
    comes back: whoever wants it again makes a new one."""
    rows = {} if field._state.adding else {str(option.id): option for option in field.options.all()}
    if given is None and field.type in WITH_OPTIONS:
        return list(rows.values())
    if given and field.type not in WITH_OPTIONS:
        raise fields.Bad("no_options_here")
    if given and len(given) > MOST_OPTIONS:
        raise fields.Bad("too_many_options")
    found = []
    for each in given or ():
        _check_texts(each["label"], LONGEST_NAME)
        option = rows.pop(str(each["id"]), None) if each.get("id") else FieldOption(field=field)
        if option is None:
            raise fields.Bad("unknown_option")
        option.name_en, option.name_ar = each["label"]["en"], each["label"]["ar"]
        option.color, option.position = each["color"], len(found)
        found.append(option)
    for option in rows.values():
        option.archived = True
    return [*found, *rows.values()]


def _kept_default(field, old_type):
    """The default of a field that gets another type stays only when the values do."""
    if field.default is None or not fields.can_convert(old_type, field.type):
        return None
    became_several = field.type in fields.MULTI and old_type not in fields.MULTI
    return [field.default] if became_several else field.default


def _default(field, raw, options):
    """As `values.read` would give it."""
    on_offer = [option.id for option in options if not option.archived]
    value = fields.clean(field.type, raw, on_offer, field.config)
    if value is None:
        return None
    if field.type in ("file", "files"):
        # A file belongs to one item, so there is none that fits every item.
        raise fields.Bad("unknown_file")
    return values.as_json(field.type, value, field.config)


def _roles(field, ids):
    ids = set(ids)
    if ids and field.scope_type == Field.Scope.ORGANIZATION:
        raise fields.Bad("org_field_cannot_be_restricted")
    found = Role.objects.filter(id__in=ids)
    if len(found) != len(ids) or not all(_acts_there(role, field.scope_type) for role in found):
        raise fields.Bad("unknown_role")
    return ids


def _acts_there(role, kind):
    """One of the role's keys acts on the field's kind of place or on what it may hold, as where a role may be given."""
    return any(CATALOGUE[key].acts_on & limits.UNDER[kind] for key in role.permissions if key in CATALOGUE)


def _save_roles(field, given):
    """Both lists are in the same rows, so the one that is not given is taken from them."""
    rows = list(field.roles.all())
    view, edit = (
        given.get(key, {row.role_id for row in rows if getattr(row, column)})
        for key, column in zip(ROLES, ("can_view", "can_edit"))
    )
    FieldRole.objects.filter(field=field).delete()
    FieldRole.objects.bulk_create(
        FieldRole(field=field, role_id=id, can_view=id in view, can_edit=id in edit) for id in view | edit
    )


def _record(action, field, user, **entry):
    place = field.place
    audit.record(
        action,
        actor=user,
        target_id=field.id,
        department_id=place.get(DEPARTMENT),
        project_id=place.get(PROJECT),
        **entry,
    )
