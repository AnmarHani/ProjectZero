# SPDX-License-Identifier: AGPL-3.0-only

"""`POST templates/{id}/preview/`: what using a template would make, row by row, before anything is made (design
11.14, "Endpoints"). The same plan is made again when the run is started, so what the person saw is what is made."""

from typing import NamedTuple
from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, tree
from orgdesk.org.models import Department, Folder
from orgdesk.proj.template_models import Template
from orgdesk.proj.tpl import payload, planner, sharing
from plane.db.models import WorkspaceMember


class Version(serializers.Field):
    """A version's number, or "draft"."""

    def to_internal_value(self, data):
        if data == "draft":
            return data
        if isinstance(data, int) and not isinstance(data, bool) and data > 0:
            return data
        raise serializers.ValidationError("A version is its number or draft", code="invalid")

    def to_representation(self, value):
        return value


class NewProject(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    identifier = serializers.RegexField(r"^[A-Za-z0-9]{1,12}$", required=False, allow_blank=True)
    lead = serializers.UUIDField(required=False, allow_null=True)


class PreviewRow(serializers.Serializer):
    start = serializers.DateField(required=False, allow_null=True)
    values = serializers.DictField(required=False, default=dict)
    project = NewProject(required=False, default=dict)


class Where(serializers.Serializer):
    project = serializers.UUIDField(required=False)
    # For a Project template: where the new project or list goes, and which of the two it is. Without `kind`, what the
    # template says.
    department = serializers.UUIDField(required=False)
    folder = serializers.UUIDField(required=False)
    kind = serializers.ChoiceField(("project", "list"), required=False)


class Preview(serializers.Serializer):
    version = Version(required=False)
    target = Where()
    rows = PreviewRow(many=True, min_length=1)
    cells = serializers.ChoiceField(("values", "text"), required=False, default="values")
    detail = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    create_labels = serializers.BooleanField(required=False, default=False)


def org_today():
    """The day in the organization's time zone (FR-24.26)."""
    return timezone.localdate(timezone=ZoneInfo(OrgSettings.get().timezone or "UTC"))


def content_of(user_id, template, wanted):
    """The version the person asked for and its payload: the published one, an older one or the draft for whoever may
    change the template, and nothing else. The draft has no version."""
    changes_it = sharing.can_change(user_id, template)
    if wanted == "draft":
        if not changes_it or template.draft is None:
            raise NotFound()
        content = template.draft
        if problems := payload.validate(content, template.kind):
            locale = i18n.current_locale()
            raise Invalid(
                "template_has_problems",
                {"problems": [problem.as_json(locale) for problem in problems]},
                message_key="templates.template_has_problems",
            )
        return None, content
    version = template.current_version
    if wanted is not None and (version is None or wanted != version.number):
        version = template.versions.filter(number=wanted).first() if changes_it else None
        if version is None:
            raise NotFound()
    if version is None:
        raise Conflict("not_published", message_key="templates.not_published")
    try:
        return version, payload.upgrade(version.payload)
    except payload.NewerFormat:
        raise Conflict("newer_format", message_key="templates.problem.newer_format") from None


def target_of(user, template, where, *, create_labels, content=None):
    """The project the template is used in, which the person must be able to add work items to; or for a Project
    template, a place where they may add a project or list, which is a list where `where` or the template's `content`
    says so."""
    locale = i18n.current_locale()
    if template.kind != Template.Kind.PROJECT:
        if "project" not in where:
            raise Invalid(
                "invalid_template", {"fields": {"target": "required"}}, message_key="templates.invalid_template"
            )
        project = access.readable(user.id)[0].filter(id=where["project"]).first()
        if project is None:
            raise NotFound()
        if not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: project.id}):
            raise Refused(
                "cannot_create_here", message_key="templates.cannot_create_here", details={"name": project.name}
            )
        return planner.Target(user, project, create_labels=create_labels, locale=locale)
    folder = Folder.objects.filter(id=where["folder"]).first() if "folder" in where else None
    department_id = folder.department_id if folder else where.get("department")
    if ("folder" in where and folder is None) or (
        department_id and not Department.objects.filter(id=department_id).exists()
    ):
        raise NotFound()
    made = where.get("kind") or ((content or {}).get("project") or {}).get("kind") or "project"
    # As Plane's New project window asks (6.7): a list is added to a department, a project anywhere.
    word = f"add_{made}" if department_id else "add_project"
    kind = "folder" if folder else "department" if department_id else "organization"
    if word not in tree.allowed(access.held(user.id), kind, department_id, folder.id if folder else None):
        raise Refused("cannot_create_here", message_key="templates.cannot_create_project")
    place = planner.NewPlace(made, department_id, folder.id if folder else None)
    return planner.Target(user, None, locale=locale, place=place)


def people_of_workspace():
    rows = WorkspaceMember.objects.filter(is_active=True, member__is_active=True).values_list(
        "member_id", "member__email", "member__display_name"
    )
    return planner.people_by_text([(str(id), email, name) for id, email, name in rows])


class Planned(NamedTuple):
    template: Template
    version: object
    content: dict
    target: planner.Target
    rows: list
    plans: list


def valid(serializer_class, data):
    """The body, or `422 invalid_template` naming the first wrong part."""
    body = serializer_class(data=data)
    if not body.is_valid():
        codes = serializers.ValidationError(body.errors).get_codes()
        fields = {key: _first(inner) for key, inner in codes.items()}
        raise Invalid("invalid_template", {"fields": fields}, message_key="templates.invalid_template")
    return body.validated_data


def planned(user, template_id, given):
    """Everything a preview and a run share: the template the person may use, the version, the target they may create
    in, and the plan of each row, within the limits of one run."""
    template = sharing.get_for(user.id, template_id)
    version, content = content_of(user.id, template, given.get("version"))
    rows = given["rows"]
    most = planner.MOST_ROWS[template.kind]
    if len(rows) > most:
        raise Invalid("too_many_rows", {"most": most}, message_key="templates.too_many_rows")
    target = target_of(user, template, given["target"], create_labels=given["create_labels"], content=content)
    today = org_today()
    typed = given["cells"] == "text"
    people = people_of_workspace() if typed else None
    plans = [
        planner.plan(
            content,
            target,
            planner.Row(start=row.get("start") or today, answers=row["values"], project=row["project"]),
            today=today,
            typed=typed,
            people=people,
        )
        for row in rows
    ]
    if template.kind == Template.Kind.PROJECT:
        planner.taken_twice(plans, target.locale)
    total = sum(len(one.items) for one in plans)
    if total > planner.MOST_ITEMS_IN_A_RUN:
        raise Invalid("too_many_items", {"most": planner.MOST_ITEMS_IN_A_RUN}, message_key="templates.too_many_items")
    return Planned(template, version, content, target, rows, plans)


class PreviewView(OdAPIView):
    access_rule = "signed_in"

    def post(self, request, template_id):
        given = valid(Preview, request.data)
        plans = planned(request.user, template_id, given).plans
        detail = given.get("detail")
        if detail is not None and detail >= len(plans):
            detail = None
        answer = []
        for one in plans:
            whole = one.as_json()
            answer.append({key: whole[key] for key in ("ok", "problems", "left_out", "top", "counts")})
        return Response({"rows": answer, "plan": plans[detail].as_json() if detail is not None else None})


def _first(codes):
    if isinstance(codes, dict):
        return _first(next(inner for inner in codes.values() if inner))
    if isinstance(codes, list):
        return _first(next(inner for inner in codes if inner))
    return codes


class RunBody(serializers.Serializer):
    version = Version(required=False)
    target = Where()
    rows = PreviewRow(many=True, min_length=1)
    cells = serializers.ChoiceField(("values", "text"), required=False, default="values")
    create_labels = serializers.BooleanField(required=False, default=False)


class Once(serializers.Serializer):
    key = serializers.CharField(max_length=64, allow_null=True)


class RunsView(OdAPIView):
    """`POST templates/{id}/runs/`: make what the template plans. 201 with the finished run, or 202 while a job makes
    it."""

    access_rule = "signed_in"

    def post(self, request, template_id):
        from orgdesk.proj.tpl import runs

        once = valid(Once, {"key": request.headers.get("Idempotency-Key")})
        given = valid(RunBody, request.data)
        run, _ = runs.start(request.user, template_id, given, once["key"])
        ended = run.state not in runs.WORKING
        return Response(runs.shape(run, i18n.current_locale()), status=201 if ended else 202)


class RunListView(OdAPIView):
    access_rule = "signed_in"

    def get(self, request):
        from orgdesk.proj.tpl import runs

        locale = i18n.current_locale()
        return Response({"results": [runs.shape(run, locale, instances=False) for run in runs.mine(request.user)]})


class RunView(OdAPIView):
    access_rule = "signed_in"

    def get(self, request, run_id):
        from orgdesk.proj.tpl import runs

        run = runs.mine(request.user).filter(id=run_id).first()
        if run is None:
            raise NotFound()
        return Response(runs.shape(run, i18n.current_locale()))


class UndoView(OdAPIView):
    access_rule = "signed_in"

    def post(self, request, run_id):
        from orgdesk.proj.tpl import runs

        return Response(runs.shape(runs.undo(request.user, run_id), i18n.current_locale()))


class RetryRow(serializers.Serializer):
    position = serializers.IntegerField(min_value=0)
    start = serializers.DateField(required=False, allow_null=True)
    values = serializers.DictField(required=False, default=dict)
    # For a Project template: what is typed for the new project, when it changes.
    project = NewProject(required=False, default=dict)


class RetryBody(serializers.Serializer):
    rows = RetryRow(many=True, min_length=1)
    cells = serializers.ChoiceField(("values", "text"), required=False, default="values")


class RetryView(OdAPIView):
    access_rule = "signed_in"

    def post(self, request, run_id):
        from orgdesk.proj.tpl import runs

        run = runs.retry(request.user, run_id, valid(RetryBody, request.data))
        ended = run.state not in runs.WORKING
        return Response(runs.shape(run, i18n.current_locale()), status=200 if ended else 202)
