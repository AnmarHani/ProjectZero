# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from orgdesk.core import i18n
from orgdesk.core.errors import OdError
from orgdesk.core.permissions import DEPARTMENT
from orgdesk.org import audience, changes, departments, grants, people, roles
from orgdesk.org.models import Department
from orgdesk.org.workspace import system_owner
from orgdesk.req import types

CODE = "DEMO"
DESK = {"name_en": "Demo desk", "name_ar": "مكتب تجريبي"}
TYPE = {"en": "Access to a system", "ar": "الوصول إلى نظام"}
ICON = {"in_use": "icon", "icon": {"name": "key", "color": "#6d7b8a"}}
SYSTEMS = {"Accounting": "المحاسبة", "Human resources": "الموارد البشرية", "Shared files": "الملفات المشتركة"}


class Command(BaseCommand):
    help = "Create a demo department with a published request type, for a local or test server only."

    def add_arguments(self, parser):
        parser.add_argument("--manager", metavar="EMAIL", required=True, help="who manages the department")
        parser.add_argument("--resolver", metavar="EMAIL", help="who resolves its requests, otherwise the manager")
        parser.add_argument("--yes", action="store_true", help="create it; without this, only say what would be made")

    def handle(self, *, manager, resolver, yes, **options):
        if Department.objects.filter(code=CODE).exists():
            self.stdout.write("Demo desk already exists.")
            return
        manager = _person(manager)
        resolver = _person(resolver) if resolver else manager
        if not yes:
            self.stdout.write(
                f"This would create the department Demo desk ({CODE}), managed by {manager.email}, and the request "
                f"type {TYPE['en']}, resolved by {resolver.email}. A department cannot be removed again. "
                "Run it with --yes to create them."
            )
            return
        try:
            _create(manager, resolver)
        except OdError as error:
            raise CommandError(i18n.t(error.message_key, "en", **error.details)) from error
        self.stdout.write(
            f"Demo desk is ready.\nSign in as any person, press New work item and choose {TYPE['en']}.\n"
            f"{resolver.email} resolves the requests and {manager.email} manages the department."
        )


def _person(email):
    if person := people.active().filter(email__iexact=email.strip()).first():
        return person
    raise CommandError(f"Nobody with an active account has the address {email}.")


def _create(manager, resolver):
    with changes.change(system_owner(), "demo data") as ch:
        desk = departments.create(ch, code=CODE, **DESK)
        for person in {manager, resolver}:
            departments.add_member(ch, desk, person)
        for role, person in (("department_manager", manager), ("resolver", resolver)):
            # `grants.grant` asks what the actor holds, and the system holds nothing.
            grants.give(ch, roles.builtin(role), audience.make([_entry(person)]), {DEPARTMENT: desk.id})
        type = types.create(ch, desk, TYPE, ICON)
        types.save_draft(ch, type, _draft())
        types.set_people(ch, type, requesters=[{"kind": "everyone"}], resolvers=[_entry(resolver)])
        types.publish(ch, type)


def _entry(person):
    return {"kind": "person", "id": person.id}


def _draft():
    questions = [
        _question("system", "dropdown", "System", "النظام", required=True, options=SYSTEMS),
        _question("reason", "long_text", "Why do you need it", "سبب الحاجة", required=True),
        _question("needed_by", "date", "Needed by", "مطلوب قبل"),
        _question("agreed", "checkbox", "I have my manager's agreement", "لدي موافقة المدير المباشر"),
    ]
    section = {"key": "about", "title": _both("About the access", "عن الوصول"), "questions": questions}
    return {"form": {"sections": [section]}, "chain": {"steps": []}}


def _question(key, type, en, ar, required=False, options=()):
    return {
        "key": key,
        "field_id": None,
        "type": type,
        "label": _both(en, ar),
        "help": _both("", ""),
        "required": required,
        "options": [{"key": en, "id": None, "label": _both(en, options[en])} for en in options],
    }


def _both(en, ar):
    return {"en": en, "ar": ar}
