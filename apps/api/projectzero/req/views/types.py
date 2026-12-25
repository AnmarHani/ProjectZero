# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import contextmanager

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.icons import Icon
from projectzero.core.permissions import DEPT_TYPES_MANAGE, TYPE
from projectzero.core.views import PzAPIView
from projectzero.core.views_branding import LinkSerializer
from projectzero.org import access, changes, placement
from projectzero.org.models import Department
from projectzero.org.views.grants import Reason
from projectzero.req import chain, conditions, types
from projectzero.req.models import RequestType
from projectzero.req.models.type import MOST_HELP_LINKS

TYPES = RequestType.objects.select_related("item_type__issue_type", "current_version")


class Text(serializers.CharField):
    """Kept as it was typed. The page saves while a person writes and shows what was saved, so a space that is taken
    away would be missing before the next word."""

    def __init__(self, **kwargs):
        super().__init__(allow_blank=True, trim_whitespace=False, **kwargs)


class Texts(serializers.Serializer):
    en = Text()
    ar = Text()


class TypeName(serializers.Serializer):
    en = Text(max_length=types.LONGEST_TEXT)
    ar = Text(max_length=types.LONGEST_TEXT)


class Row(serializers.Serializer):
    """The browser makes the key, and it never changes."""

    key = serializers.CharField(max_length=64)


class Option(Row):
    id = serializers.CharField(max_length=36, allow_null=True)
    label = Texts()


class Conditional(serializers.Serializer):
    """What stands here only under conditions. `types` looks at the tree. None is left out, as in older drafts."""

    only_when = serializers.JSONField(required=False, allow_null=True)

    def validate(self, row):
        if not row.get("only_when"):
            row.pop("only_when", None)
        return row


class QuestionConfig(serializers.Serializer):
    currency = serializers.RegexField(r"^[A-Z]{3}$")


class Question(Row, Conditional):
    field_id = serializers.CharField(max_length=36, allow_null=True)
    type = serializers.CharField()
    label = Texts()
    help = Texts()
    required = serializers.BooleanField()
    options = Option(many=True)
    config = QuestionConfig(required=False)


class Section(Row, Conditional):
    title = Texts()
    questions = Question(many=True)


class Form(serializers.Serializer):
    sections = Section(many=True)


class Approver(serializers.Serializer):
    """A person or a team by ID, or a role that the request at hand gives to somebody."""

    kind = serializers.ChoiceField(("person", "team", "role"))
    id = serializers.UUIDField(required=False)
    role = serializers.ChoiceField(chain.ROLES, required=False)

    def validate(self, approver):
        """Whether the person or team is there is asked when the draft is published, because they can leave any day."""
        if approver.keys() != {"kind", "role" if approver["kind"] == "role" else "id"}:
            raise serializers.ValidationError("Needs an ID or a role")
        return {name: str(value) for name, value in approver.items()}


class Alternative(Approver):
    kind = serializers.ChoiceField(("person", "team"))


class Target(serializers.Serializer):
    minutes = serializers.IntegerField(min_value=1, max_value=525600)


class Step(Row, Conditional):
    name = Texts()
    rule = serializers.ChoiceField(chain.RULES)
    approvers = Approver(many=True, max_length=chain.MOST_APPROVERS)
    alternative = Alternative(many=True, max_length=chain.MOST_APPROVERS, required=False)
    target = Target(allow_null=True, required=False)
    hand_over = serializers.BooleanField(required=False)
    escalate_after = serializers.IntegerField(min_value=1, max_value=525600, allow_null=True, required=False)


class Chain(Conditional):
    steps = Step(many=True)


class Draft(serializers.Serializer):
    """`types.save_draft` looks at the content, so that it can name the row that has to be put right."""

    form = Form()
    chain = Chain()
    targets = serializers.JSONField(required=False, allow_null=True)


class NewType(serializers.Serializer):
    name = TypeName()
    icon = Icon()
    folder = serializers.UUIDField(allow_null=True, default=None)


class Copy(serializers.Serializer):
    name = TypeName()
    department = serializers.UUIDField()
    folder = serializers.UUIDField(allow_null=True, default=None)


class TypeChange(Reason):
    name = TypeName(required=False)
    icon = Icon(required=False)
    draft = Draft(required=False)
    admins_can_read = serializers.BooleanField(required=False)
    # All of them, in order. They apply at once.
    help_links = LinkSerializer(many=True, max_length=MOST_HELP_LINKS, required=False)


def _summary(type):
    en, ar = type.item_type.name_en, type.item_type.name_ar
    return {
        "id": type.id,
        "department_id": type.department_id,
        "name": i18n.name(en, ar, i18n.current_locale()),
        "icon": type.item_type.issue_type.logo_props,
        "state": type.state,
        "version": type.current_version and type.current_version.number,
        "unpublished_changes": types.has_unpublished_changes(type),
        "updated_at": type.updated_at,
    }


def _answer(type_id, user_id, status=200):
    """Who may send to the type, read its requests and resolve them is said by roles: `GET /api/pz/grants/?place=`."""
    type = get_object_or_404(TYPES, id=type_id)
    return Response(
        {
            **_summary(type),
            "draft": chain.draft_with_steps(type.draft),
            # For the preview, which acts as if whoever builds the type filled it in.
            "calendar": conditions.calendar(),
            "my_departments": sorted(conditions.of_requester(user_id).get(conditions.DEPARTMENT, ())),
            "admins_can_read": type.admins_can_read,
            "help_links": types.help_links(type),
        },
        status=status,
    )


class RequestTypesView(PzAPIView):
    """The list is for whoever builds the types of the whole department. A new one may also go into a folder where the
    person builds them."""

    access_rule = DEPT_TYPES_MANAGE
    write_rule = "custom"

    def get(self, request, department_id):
        rows = [_summary(type) for type in TYPES.filter(department=department_id)]
        return Response({"results": sorted(rows, key=lambda row: row["name"]["label"].lower())})

    def post(self, request, department_id):
        body = NewType(data=request.data)
        body.is_valid(raise_exception=True)
        new = body.validated_data
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            folder = placement.check_add(request.user.id, "add_type", department_id, new["folder"])
            type = types.create(ch, department, **new | {"folder": folder})
        return _answer(type.id, request.user.id, status=201)


class _OneType(PzAPIView):
    """For whoever builds this type, through a role on it, its folder or its department. For all others it does not
    exist."""

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not access.can(request.user.id, DEPT_TYPES_MANAGE, {TYPE: kwargs["type_id"]}):
            raise NotFound()

    @contextmanager
    def _change(self, reason=None):
        with changes.change(self.request.user, reason) as ch:
            yield ch, get_object_or_404(TYPES, id=self.kwargs["type_id"])


class RequestTypeView(_OneType):
    def get(self, request, type_id):
        return _answer(type_id, request.user.id)

    def patch(self, request, type_id):
        """What is left out stays as it is."""
        body = TypeChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with self._change(wanted.pop("reason", None)) as (ch, type):
            draft, links = wanted.pop("draft", type.draft), wanted.pop("help_links", None)
            types.update(ch, type, **wanted)
            types.save_draft(ch, type, chain.draft_with_steps(draft, validate=True))
            if links is not None:
                types.set_help_links(ch, type, links)
        return _answer(type_id, request.user.id)

    def delete(self, request, type_id):
        with self._change() as (ch, type):
            types.delete(ch, type)
        return Response(status=204)


class PublishView(_OneType):
    def post(self, request, type_id):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        with self._change(body.validated_data.get("reason")) as (ch, type):
            type.draft = chain.draft_with_steps(type.draft, validate=True)
            types.publish(ch, type)
        return _answer(type_id, request.user.id)


class RetireView(_OneType):
    def post(self, request, type_id):
        with self._change() as (ch, type):
            types.retire(ch, type)
        return _answer(type_id, request.user.id)


class CopyView(_OneType):
    def post(self, request, type_id):
        """A new draft where the person builds types."""
        body = Copy(data=request.data)
        body.is_valid(raise_exception=True)
        new = body.validated_data
        with self._change() as (ch, type):
            folder = placement.check_add(request.user.id, "add_type", new["department"], new["folder"])
            department = get_object_or_404(Department, id=new["department"])
            made = types.copy(ch, type, department, new["name"], folder)
        return _answer(made.id, request.user.id, status=201)
