# SPDX-License-Identifier: AGPL-3.0-only

"""The five example templates that come with OrgDesk, each in English and in Arabic (FR-24.65, design 11.14).

Each file of this folder holds one example in both languages: a text that differs is written `{"en": …, "ar": …}`,
and `edition` keeps one of the two everywhere but in the variables, whose names are always in both. A label or a
status of the English edition keeps its Arabic name as its second name.

The ten rows are made the first time the list of templates is asked for. When a file changes in a later release, its
two examples get a new version, so a schedule or a person that used the older one is not changed under them.
"""

import json
import logging
from functools import cache
from pathlib import Path

from django.db import IntegrityError, transaction

from orgdesk.proj.template_models import Template, TemplateVersion
from orgdesk.proj.tpl import payload as payloads

log = logging.getLogger(__name__)

FOLDER = Path(__file__).parent
NAMES = ("onboarding", "monthly_closing", "software_release", "client_project", "event")
LANGUAGES = ("en", "ar")
KEYS = tuple(f"{name}:{language}" for name in NAMES for language in LANGUAGES)
# Lists whose rows have a name and, in the English edition, a second name in Arabic.
SECOND_NAMED = ("labels", "states")

# Whether this process has once brought the examples up to date with the files.
_checked = False


@cache
def source(name):
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))


def _both(value):
    return isinstance(value, dict) and set(value) == set(LANGUAGES) and all(isinstance(v, str) for v in value.values())


def edition(value, language, *, within=None):
    """`value` with one language kept, the variables aside."""
    if _both(value):
        return value[language]
    if isinstance(value, list):
        return [edition(one, language, within=within) for one in value]
    if not isinstance(value, dict):
        return value
    kept = {}
    for key, one in value.items():
        if key == "variables":
            kept[key] = one
        elif key == "name" and within in SECOND_NAMED and _both(one):
            kept["name"] = one[language]
            if language == "en":
                kept["name_ar"] = one["ar"]
        else:
            kept[key] = edition(one, language, within=key)
    return kept


def editions():
    """`(example_key, kind, name, description, payload)` of the ten examples."""
    for name in NAMES:
        found = source(name)
        for language in LANGUAGES:
            yield (
                f"{name}:{language}",
                found["kind"],
                found["name"][language],
                found["description"][language],
                edition(found["payload"], language),
            )


def ensure():
    """Makes the examples that are missing and publishes a new version of those whose file changed.

    After the first look in a process this costs one count, which also notices a database made afresh."""
    global _checked
    if _checked and Template.objects.filter(example_key__in=KEYS).count() == len(KEYS):
        return
    for key, kind, name, description, content in editions():
        if problems := payloads.validate(content, kind):
            # The tests keep this from happening; an example that would not work is left out, not half made.
            log.error("The example template %s has problems: %s", key, [problem.code for problem in problems])
            continue
        try:
            with transaction.atomic():
                _bring_up_to_date(key, kind, name, description, content)
        except IntegrityError:
            # Another request made it at the same moment.
            pass
    _checked = True


def _bring_up_to_date(key, kind, name, description, content):
    language = key.rsplit(":", 1)[1]
    names = {f"name_{language}": name, f"description_{language}": description}
    template = (
        Template.objects.select_for_update(of=("self",))
        .filter(example_key=key)
        .select_related("current_version")
        .first()
    )
    if template is None:
        template = Template.objects.create(kind=kind, example_key=key, **names)
        number = 1
    elif template.current_version and template.current_version.payload == content:
        changed = [field for field, value in names.items() if getattr(template, field) != value]
        if changed:
            for field in changed:
                setattr(template, field, names[field])
            template.save(update_fields=[*changed, "updated_at"])
        return
    else:
        for field, value in names.items():
            setattr(template, field, value)
        number = (template.current_version.number if template.current_version else 0) + 1
    template.current_version = TemplateVersion.objects.create(
        template=template,
        number=number,
        format=payloads.FORMAT,
        payload=content,
        counts=payloads.counts(content),
    )
    template.save()
