# SPDX-License-Identifier: AGPL-3.0-only

import csv
from collections import defaultdict

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from projectzero.core.errors import Invalid, Refused
from projectzero.core.i18n import LOCALES, current_locale, t
from projectzero.core.permissions import ORG_PEOPLE_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, invitations, people
from projectzero.org.access import limits
from projectzero.org.models import Department, Invitation, Role, Team
from projectzero.org.views.grants import Place
from plane.app.serializers import WorkSpaceMemberInvitePublicSerializer
from plane.app.views.workspace.invite import WorkspaceInvitationsViewset
from plane.db.models import User

MAX_PEOPLE = 500
MAX_KB = 128
COLUMNS = ("email", "manager_email", "teams", "departments", "locale")


class Address(serializers.Serializer):
    """Plane also sends a `role`. Nobody reads it: everyone has the same one in the workspace."""

    email = serializers.EmailField(max_length=255)


class PresetGrant(serializers.Serializer):
    role = serializers.PrimaryKeyRelatedField(queryset=Role.objects.all())
    place = Place()


class NewInvitations(serializers.Serializer):
    emails = Address(many=True, allow_empty=False, max_length=MAX_PEOPLE)
    manager = serializers.PrimaryKeyRelatedField(queryset=people.active(), allow_null=True, required=False)
    teams = serializers.PrimaryKeyRelatedField(queryset=Team.objects.all(), many=True, required=False)
    departments = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), many=True, required=False)
    grants = PresetGrant(many=True, required=False)
    locale = serializers.ChoiceField(LOCALES, allow_null=True, required=False)


class InvitationsView(PzAPIView, WorkspaceInvitationsViewset):
    """Plane's list of open invitations. Each row has `pz`: {expires_at, expired}, and no link: it was shown to the
    inviter when they made the invitation, and only a hash of its secret is kept."""

    access_rule = ORG_PEOPLE_MANAGE
    parser_classes = [JSONParser, MultiPartParser]

    def get_queryset(self):
        return super().get_queryset().filter(accepted=False)

    def get_serializer_class(self):
        return WorkSpaceMemberInvitePublicSerializer  # without Plane's token

    def list(self, request, slug):
        answer = super().list(request, slug=slug)
        until = dict(Invitation.objects.values_list("pk", "expires_at"))
        usable = set(invitations.open_invitations().values_list("pk", flat=True))
        for row in answer.data:
            row["pz"] = {"expires_at": until.get(row["id"]), "expired": row["id"] not in usable}
        return answer

    def create(self, request, slug):
        """One preset for all `emails`, or a CSV `file` with a preset in each row. With `?preview=1` the file is only
        checked."""
        if file := request.FILES.get("file"):
            rows, problems = _Table(request.user, file).read()
            if "preview" in request.query_params:
                return Response({"rows": [_shown(row) for row in rows], "problems": problems})
            if problems:
                raise Invalid("csv_has_problems", {"problems": problems}, message_key="people.csv_has_problems")
            wanted = [(row["email"], row["preset"]) for row in rows]
        else:
            body = NewInvitations(data=request.data)
            body.is_valid(raise_exception=True)
            preset = body.validated_data
            emails = {address["email"].lower() for address in preset.pop("emails")}
            wanted = [(email, preset) for email in sorted(emails)]

        with changes.change(request.user) as ch:
            made = [(email, *invitations.invite(ch, email, preset)) for email, preset in wanted]
        return Response(
            [
                {"id": invitation.pk, "email": email, "expires_at": invitation.expires_at, "link": link}
                for email, invitation, link in made
            ],
            status=201,
        )

    def destroy(self, request, slug, pk):
        with changes.change(request.user) as ch:
            invitations.cancel(ch, get_object_or_404(self.get_queryset(), pk=pk))
        return Response(status=204)


class _Table:
    """A file of people to invite, one in each row. Several teams or departments in a cell have `;` between them.

    Everything wrong in it is found at once. What a cell holds is only compared and repeated as text, never run.
    """

    def __init__(self, inviter, file):
        self.inviter, self.file = inviter, file
        self.problems = []

    def read(self):
        """(rows, problems). A row is {row, email, preset}, with what could be understood of it."""
        cells = self._cells()
        emails = {row["email"].lower() for _, row in cells} | {row["manager_email"].lower() for _, row in cells}
        self.accounts = set(User.objects.filter(email__in=emails).values_list("email", flat=True))
        self.people = {person.email: person for person in people.active().filter(email__in=emails)}
        self.named = {Team: defaultdict(set), Department: defaultdict(set)}
        for model, named in self.named.items():
            for row in model.objects.labelled(current_locale()):
                for name in {row.name_en, row.name_ar, getattr(row, "code", "")} - {""}:
                    named[name.casefold()].add(row)
        self.refused = {}

        rows, first = [], {}
        for number, row in cells:
            email = self._email(number, row["email"].lower(), first)
            manager = row["manager_email"].lower()
            if manager and manager not in self.people:
                self._problem(number, "manager_email", manager, "row_manager_unknown")
            locale = row["locale"].lower()
            if locale and locale not in LOCALES:
                self._problem(number, "locale", locale, "row_not_a_language")
            preset = {
                "manager": self.people.get(manager),
                "teams": self._all(number, "teams", row, Team, "row_not_a_team"),
                "departments": self._all(number, "departments", row, Department, "row_not_a_department"),
                "locale": locale if locale in LOCALES else None,
            }
            rows.append({"row": number, "email": email, "preset": preset})
        return rows, self.problems

    def _cells(self):
        """[(number of the row, {column: text})]. Size and rows are counted before it is read as a table."""
        if self.file.size > MAX_KB * 1024:
            size = -(-self.file.size // 1024)
            raise Invalid("csv_too_large", {"size": size, "limit": MAX_KB}, message_key="people.csv_too_large")
        try:
            text = self.file.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            text = "\0"
        if "\0" in text:
            raise Invalid("csv_not_text", message_key="people.csv_not_text")
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        count = sum(1 for line in lines if line.strip(" ,")) - 1
        if count > MAX_PEOPLE:
            details = {"rows": count, "limit": MAX_PEOPLE}
            raise Invalid("csv_too_many_rows", details, message_key="people.csv_too_many_rows")

        table = csv.reader(lines)
        columns = [name.strip().lower() for name in next(table, [])]
        if "email" not in columns or len(set(columns)) < len(columns) or not set(columns) <= set(COLUMNS):
            raise Invalid("csv_columns", {"columns": ", ".join(COLUMNS)}, message_key="people.csv_columns")
        if count < 1:
            raise Invalid("csv_empty", message_key="people.csv_empty")
        empty = dict.fromkeys(COLUMNS, "")
        rows = [(table.line_num, [cell.strip() for cell in row]) for row in table]
        return [(number, empty | dict(zip(columns, row, strict=False))) for number, row in rows if any(row)]

    def _email(self, number, email, first):
        try:
            Address().fields["email"].run_validation(email)
        except serializers.ValidationError:
            self._problem(number, "email", email, "row_not_an_address")
        else:
            if email in first:
                self._problem(number, "email", email, "row_repeated", first=first[email])
            elif email in self.accounts:
                self._problem(number, "email", email, "row_has_account")
            first.setdefault(email, number)
        return email

    def _all(self, number, column, row, model, unknown):
        """What the names in a cell stand for."""
        found = []
        for name in filter(None, (name.strip() for name in row[column].split(";"))):
            named = self.named[model].get(name.casefold(), set())
            if len(named) != 1:
                self._problem(number, column, name, "row_ambiguous" if named else unknown)
                continue
            [one] = named
            if self._is_refused(one):
                self._problem(number, column, name, "row_confers_more")
            found.append(one)
        return list(dict.fromkeys(found))

    def _is_refused(self, joined):
        if joined not in self.refused:
            try:
                limits.check_membership(self.inviter, joined)
                self.refused[joined] = False
            except Refused:
                self.refused[joined] = True
        return self.refused[joined]

    def _problem(self, number, column, value, code, **more):
        message = t(f"people.{code}", row=number, value=value, **more)
        self.problems.append({"row": number, "column": column, "value": value, "code": code, "message": message})


def _shown(row):
    preset = row["preset"]
    manager = preset["manager"]
    return {
        "row": row["row"],
        "email": row["email"],
        "manager": manager and {"id": manager.id, "display_name": manager.display_name},
        "teams": [{"id": team.id, "label": team.label} for team in preset["teams"]],
        "departments": [{"id": it.id, "code": it.code, "label": it.label} for it in preset["departments"]],
        "locale": preset["locale"],
    }
