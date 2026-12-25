# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from projectzero.core import i18n
from projectzero.core.errors import PzError
from projectzero.core.permissions import DEPARTMENT
from projectzero.org import audience, changes, departments, grants, people, roles
from projectzero.org.models import Department
from projectzero.org.workspace import system_owner
from projectzero.req import types
from projectzero.req.models import RequestType

CODE = "DEMO"
DESK = {"name_en": "Demo desk", "name_ar": "مكتب تجريبي"}
TYPE = {"en": "Access to a system", "ar": "الوصول إلى نظام"}
ICON = {"in_use": "icon", "icon": {"name": "key", "color": "#6d7b8a"}}
SYSTEMS = {"Accounting": "المحاسبة", "Human resources": "الموارد البشرية", "Shared files": "الملفات المشتركة"}


class Command(BaseCommand):
    help = "Create a demo department with a published request type, for a local or test server only."

    def add_arguments(self, parser):
        parser.add_argument("--manager", metavar="EMAIL", help="who manages the department, to create it")
        parser.add_argument("--resolver", metavar="EMAIL", help="who resolves its requests, otherwise the manager")
        parser.add_argument(
            "--approver",
            metavar="EMAIL",
            help="give the type two approval steps: the manager of the department, then this person",
        )
        parser.add_argument("--yes", action="store_true", help="create it; without this, only say what would be made")

    def handle(self, *, manager, resolver, approver, yes, **options):
        is_there = Department.objects.filter(code=CODE).exists()
        if not is_there and not manager:
            raise CommandError("There is no Demo desk yet. Say who manages it with --manager.")
        approver = _person(approver) if approver else None
        if is_there and (approver is None or _has_steps(approver)):
            self.stdout.write("Demo desk already exists.")
            return
        plan = []
        if not is_there:
            manager = _person(manager)
            resolver = _person(resolver) if resolver else manager
            plan.append(
                f"the department Demo desk ({CODE}), managed by {manager.email}, and the request type {TYPE['en']}, "
                f"resolved by {resolver.email}. A department cannot be removed again"
            )
        if approver:
            plan.append(f"two approval steps for {TYPE['en']}: the department's manager, then {approver.email}")
        if not yes:
            self.stdout.write("\n".join(f"This would create {each}." for each in plan))
            self.stdout.write("Run it with --yes to create them.")
            return
        try:
            with changes.change(system_owner(), "demo data") as ch:
                if not is_there:
                    _create(ch, manager, resolver)
                if approver:
                    _add_steps(ch, approver)
        except PzError as error:
            raise CommandError(i18n.t(error.message_key, "en", **error.details)) from error
        self.stdout.write("\n".join(f"Created {each}." for each in plan))
        self.stdout.write(f"Sign in as any person, press New work item and choose {TYPE['en']}.")


def _person(email):
    if person := people.active().filter(email__iexact=email.strip()).first():
        return person
    raise CommandError(f"Nobody with an active account has the address {email}.")


def _create(ch, manager, resolver):
    desk = departments.create(ch, code=CODE, **DESK)
    # `add_member` and `grants.grant` ask what the actor holds, and the system holds nothing.
    for person in {manager, resolver}:
        departments.join(ch, desk, person)
    grants.give(ch, roles.builtin("manager"), audience.make([_entry(manager)]), {DEPARTMENT: desk.id})
    type = types.create(ch, desk, TYPE, ICON)
    types.save_draft(ch, type, _draft())
    for role, entry in (("requester", {"kind": "everyone"}), ("resolver", _entry(resolver))):
        grants.give(ch, roles.builtin(role), audience.make([entry]), {"type": type.id})
    types.publish(ch, type)


def _add_steps(ch, approver):
    type = _type()
    types.save_draft(ch, type, {**type.draft, "chain": _chain(approver)})
    types.publish(ch, type)


def _has_steps(approver):
    return types.definition(_type())["chain"] == _chain(approver)


def _type():
    if type := RequestType.objects.filter(department__code=CODE, item_type__name_en=TYPE["en"]).first():
        return type
    raise CommandError(f"Demo desk has no request type called {TYPE['en']} any more.")


def _entry(person):
    return {"kind": "person", "id": str(person.id)}


def _draft():
    questions = [
        _question("system", "dropdown", "System", "النظام", required=True, options=SYSTEMS),
        _question("reason", "long_text", "Why do you need it", "سبب الحاجة", required=True),
        _question("needed_by", "date", "Needed by", "مطلوب قبل"),
        _question("agreed", "checkbox", "I have my manager's agreement", "لدي موافقة المدير المباشر"),
    ]
    section = {"key": "about", "title": _both("About the access", "عن الوصول"), "questions": questions}
    return {"form": {"sections": [section]}, "chain": {"steps": []}}


def _chain(approver):
    steps = (
        ("manager", "Manager approval", "موافقة المدير", {"kind": "role", "role": "department_manager"}),
        ("second", "Second approval", "الموافقة الثانية", _entry(approver)),
    )
    return {
        "steps": [
            {"key": key, "name": _both(en, ar), "rule": "any", "approvers": [line]} for key, en, ar, line in steps
        ]
    }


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
