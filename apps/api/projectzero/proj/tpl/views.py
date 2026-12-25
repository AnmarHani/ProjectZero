# SPDX-License-Identifier: AGPL-3.0-only

"""The addresses that list, make, change, share, duplicate, publish, restore and delete templates ("Endpoints")."""

import copy
import json
import uuid

from django.db import transaction
from django.db.models import Case, Count, F, IntegerField, Max, Prefetch, Q, Value, When
from django.db.models.functions import Coalesce, Lower, NullIf
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.settings import api_settings

from projectzero.core import audit, i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView, page_size
from projectzero.org import access, changes
from projectzero.org.models import Department, ProjectPlace, Team
from projectzero.org.views.grants import Entry
from projectzero.proj.template_models import Schedule, Template, TemplatePlace, TemplateVersion
from projectzero.proj.tpl import examples, orphans, payload, schedules, sharing

PAGE = 50
# A draft is at most this many bytes of JSON (limits).
MOST_BYTES = payload.MOST_BYTES


def empty_payload(kind):
    """Format 1 with nothing in it yet."""
    return {
        "format": payload.FORMAT,
        "kind": kind,
        "variables": [],
        "items": [],
        "links": [],
        "cycles": [],
        "modules": [],
        "project": None,
    }


class Names(serializers.Serializer):
    en = serializers.CharField(max_length=255, allow_blank=True, default="")
    ar = serializers.CharField(max_length=255, allow_blank=True, default="")


class Descriptions(serializers.Serializer):
    en = serializers.CharField(max_length=5000, allow_blank=True, default="", trim_whitespace=False)
    ar = serializers.CharField(max_length=5000, allow_blank=True, default="", trim_whitespace=False)


class NewTemplate(serializers.Serializer):
    kind = serializers.ChoiceField(Template.Kind.choices)
    name = Names()
    description = Descriptions(required=False)
    logo_props = serializers.DictField(required=False)


class TemplateChange(serializers.Serializer):
    name = Names(required=False)
    description = Descriptions(required=False)
    logo_props = serializers.DictField(required=False)
    draft = serializers.JSONField(required=False, allow_null=True)
    draft_rev = serializers.IntegerField(required=False, min_value=0)


class PlaceEntry(serializers.Serializer):
    kind = serializers.ChoiceField(TemplatePlace.PlaceType.choices)
    id = serializers.UUIDField(required=False)

    def validate(self, entry):
        if entry["kind"] != TemplatePlace.PlaceType.ORGANIZATION and "id" not in entry:
            raise serializers.ValidationError("A place needs its ID", code="required")
        return entry


class Sharing(serializers.Serializer):
    audience = Entry(many=True)
    places = PlaceEntry(many=True)


def _first_problem(codes):
    """The code of the first problem in the codes of a serializer's errors."""
    if isinstance(codes, dict):
        return _first_problem(next(inner for key, inner in codes.items() if inner))
    if isinstance(codes, list):
        return _first_problem(next(inner for inner in codes if inner))
    return codes


def _invalid(fields):
    return Invalid("invalid_template", {"fields": fields}, message_key="templates.invalid_template")


def _checked(serializer, data):
    """The values, or `422 invalid_template` with the code of the first problem of each field."""
    body = serializer(data=data)
    if body.is_valid():
        return body.validated_data
    codes = serializers.ValidationError(body.errors).get_codes()
    if api_settings.NON_FIELD_ERRORS_KEY in codes:
        codes = {"body": codes.pop(api_settings.NON_FIELD_ERRORS_KEY), **codes}
    raise _invalid({key: _first_problem(inner) for key, inner in codes.items()})


def _named(names):
    if not (names["en"].strip() or names["ar"].strip()):
        raise _invalid({"name": "no_name"})
    return names["en"].strip(), names["ar"].strip()


def _draft(template, draft):
    """A draft is any payload of the template's kind until it is published, which checks it whole."""
    if draft is None:
        return None
    if not isinstance(draft, dict) or draft.get("kind") != template.kind:
        raise _invalid({"draft": "wrong_kind"})
    if len(json.dumps(draft, ensure_ascii=False).encode()) > MOST_BYTES:
        raise Invalid("template_too_big", {"most_bytes": MOST_BYTES}, message_key="templates.template_too_big")
    return draft


def _with_names(rows, locale):
    """The owner, the version, the places and the audience with what each is called, in the same few queries for any
    number of templates."""
    return rows.select_related("owner", "current_version").prefetch_related(
        "places",
        "audience__entries__user",
        Prefetch("audience__entries__team", Team.objects.labelled(locale)),
        Prefetch("audience__entries__department", Department.objects.labelled(locale)),
    )


class Rows:
    """Turns templates into the answer's `Template`. Whoever may not change one sees no audience, and only the places
    they can read, so a team's or a place's name does not travel with a template."""

    def __init__(self, user_id, locale, templates):
        self.user_id, self.locale = user_id, locale
        self.templates = list(templates)
        everyone = [row for template in self.templates for row in template.places.all()]
        self.labels = sharing.place_labels(everyone, locale)
        ids = [row.id for row in everyone]
        self.readable = (
            set(TemplatePlace.objects.filter(sharing.readable_places(user_id), id__in=ids).values_list("id", flat=True))
            if ids
            else set()
        )
        self.hides = any(template.example_key for template in self.templates) and sharing.hides_examples(user_id)
        # Who may change a template learns how many schedules use it; anyone else, how many of theirs do.
        live = Schedule.objects.filter(template__in=[template.id for template in self.templates]).exclude(
            state=Schedule.State.ENDED
        )
        self.schedules = dict(live.values_list("template").annotate(n=Count("id")))
        self.my_schedules = dict(live.filter(owner=user_id).values_list("template").annotate(n=Count("id")))

    def row(self, template):
        changes_it = sharing.can_change(self.user_id, template)
        shown = [place for place in template.places.all() if changes_it or place.id in self.readable]
        version, audience, owner = template.current_version, template.audience, template.owner
        entries = Entry(audience.entries.all(), many=True).data if changes_it and audience else []
        places = [
            {"kind": kind, "id": id, "label": self.labels.get((kind, id), "")}
            for kind, id in map(sharing.key_of, shown)
        ]
        return {
            "id": template.id,
            "created_at": template.created_at,
            "kind": template.kind,
            "name": i18n.name(template.name_en, template.name_ar, self.locale),
            "description": i18n.name(template.description_en, template.description_ar, self.locale),
            "logo_props": template.logo_props,
            "owner": owner and {"id": owner.id, "display_name": owner.display_name},
            "mine": template.owner_id == self.user_id,
            "example": template.example_key is not None,
            "hidden": template.hidden_at is not None,
            "sharing": {
                "state": "shared" if audience or template.places.all() else "private",
                "reach": sharing.reach(template) if changes_it else None,
                "audience": sorted(entries, key=lambda entry: (entry["kind"], entry["label"])),
                "places": sorted(places, key=lambda place: (place["kind"], place["label"].lower())),
            },
            "version": version and {"number": version.number, "published_at": version.published_at},
            "has_draft": template.draft is not None,
            "counts": version.counts if version else {},
            "uses": template.uses,
            "last_used_at": template.last_used_at,
            "schedules": (self.schedules if changes_it else self.my_schedules).get(template.id, 0),
            "can": {
                "use": version is not None and template.hidden_at is None,
                "change": changes_it,
                "share": changes_it,
                "delete": changes_it,
                "hide": bool(template.example_key) and self.hides,
            },
        }


def _answer(request, template_id, status=200, version_number=None):
    user_id, locale = request.user.id, i18n.current_locale()
    template = _with_names(sharing.visible_to(user_id).filter(id=template_id), locale).first()
    if template is None:
        raise NotFound()
    found = Rows(user_id, locale, [template]).row(template)
    changes_it = found["can"]["change"]
    version = template.current_version
    if version_number is not None:
        # An earlier version is for those who may restore it.
        version = template.versions.filter(number=version_number).first() if changes_it else None
        if version is None:
            raise NotFound()
    found["payload"] = version and version.payload
    if changes_it:
        found["draft"], found["draft_rev"] = template.draft, template.draft_rev
        found.update(sharing.what_sharing_shows(request.user.id, template))
    return Response(found, status=status)


def _changeable(user_id, template_id):
    """Locked. One the person sees and may not change is refused; one they do not see does not exist."""
    template = sharing.get_for(user_id, template_id, lock=True)
    if not sharing.can_change(user_id, template):
        raise Refused("cannot_change_template", message_key="templates.cannot_change_template")
    return template


def _project_of(user_id, value):
    """The project of `?project=` if the person can read it. Any other value changes nothing, so the order of the list
    tells nothing about a project they cannot read."""
    try:
        project_id = uuid.UUID(value)
    except ValueError:
        return None
    return access.readable(user_id)[0].filter(id=project_id).values_list("id", flat=True).first()


class TemplatesView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        user_id, locale = request.user.id, i18n.current_locale()
        query = request.query_params
        examples.ensure()
        # A template made for a schedule is listed under "Repeating" only. An example is listed in the reader's
        # language, and one that is hidden only among the examples of those who may show it again.
        origin = query.get("origin") or ""
        hidden = origin == "examples" and sharing.hides_examples(user_id)
        rows = sharing.visible_to(user_id, hidden_examples=hidden).filter(for_schedule=origin == "repeating")
        rows = rows.filter(Q(example_key=None) | Q(example_key__endswith=f":{locale}"))
        if kind := query.get("kind"):
            if kind not in Template.Kind.values:
                raise _invalid({"kind": "invalid_choice"})
            rows = rows.filter(kind=kind)
        match origin:
            case "":
                pass
            case "mine":
                rows = rows.filter(owner=user_id)
            case "shared":
                rows = rows.filter(example_key=None).exclude(owner=user_id)
            case "examples":
                rows = rows.exclude(example_key=None)
            case "repeating":
                rows = rows.filter(owner=user_id)
            case _:
                raise _invalid({"origin": "invalid_choice"})
        if words := query.get("q", "").strip():
            rows = rows.filter(Q(name_en__icontains=words) | Q(name_ar__icontains=words))
        first = Value(0)
        project_id = _project_of(user_id, query["project"]) if query.get("project") else None
        if project_id:
            rows, first = _for_project(rows, project_id)
        # Rank the complete visible set before slicing pages. Examples come after
        # real templates, even if an example has been used more recently.
        preferred, fallback = ("name_ar", "name_en") if locale == "ar" else ("name_en", "name_ar")
        label = Lower(Coalesce(NullIf(preferred, Value("")), fallback))
        orderings = {
            "recent": [F("last_used_at").desc(nulls_last=True), label],
            "name": [label],
            "uses": [F("uses").desc(), label],
        }
        order = query.get("order") or "recent"
        if order not in orderings:
            raise _invalid({"order": "invalid_choice"})
        rows = rows.annotate(
            first=first, example_rank=Case(When(example_key=None, then=Value(0)), default=Value(1))
        ).order_by("first", "example_rank", *orderings[order], "id")
        try:
            start = max(int(query.get("cursor") or 0), 0)
        except ValueError:
            start = 0
        size = page_size(request, PAGE)
        page = list(_with_names(rows, locale)[start : start + size + 1])
        made = Rows(user_id, locale, page[:size])
        return Response(
            {
                "results": [made.row(template) for template in made.templates],
                "next_cursor": str(start + size) if len(page) > size else None,
            }
        )

    def post(self, request):
        if not sharing.can_create(request.user.id):
            raise Refused("cannot_create", message_key="templates.cannot_create")
        values = _checked(NewTemplate, request.data)
        name_en, name_ar = _named(values["name"])
        description = values.get("description", {"en": "", "ar": ""})
        template = Template.objects.create(
            kind=values["kind"],
            name_en=name_en,
            name_ar=name_ar,
            description_en=description["en"],
            description_ar=description["ar"],
            logo_props=values.get("logo_props", {}),
            owner=request.user,
            draft=empty_payload(values["kind"]),
        )
        return _answer(request, template.id, status=201)


def _for_project(rows, project_id):
    """Those shared with the project, or with its department or folder, come first. A Project template makes a new
    project and a list has no cycles, so those kinds cannot be used there."""
    rows = rows.exclude(kind=Template.Kind.PROJECT)
    place = ProjectPlace.objects.filter(project=project_id).first()
    if place and place.kind == ProjectPlace.Kind.LIST:
        rows = rows.exclude(kind=Template.Kind.CYCLE)
    here = Q(place_type=TemplatePlace.PlaceType.ORGANIZATION) | Q(
        place_type=TemplatePlace.PlaceType.PROJECT, project=project_id
    )
    if place and place.department_id:
        here |= Q(place_type=TemplatePlace.PlaceType.DEPARTMENT, department=place.department_id)
    if place and place.folder_id:
        here |= Q(place_type=TemplatePlace.PlaceType.FOLDER, folder=place.folder_id)
    shared_here = TemplatePlace.objects.filter(here).values("template")
    return rows, Case(When(id__in=shared_here, then=Value(0)), default=Value(1), output_field=IntegerField())


class TemplateView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, template_id):
        number = request.query_params.get("version")
        if number is not None and not number.isdigit():
            raise NotFound()
        return _answer(request, template_id, version_number=None if number is None else int(number))

    def patch(self, request, template_id):
        values = _checked(TemplateChange, request.data)
        with transaction.atomic():
            template = _changeable(request.user.id, template_id)
            if "name" in values:
                template.name_en, template.name_ar = _named(values["name"])
            if "description" in values:
                template.description_en = values["description"]["en"]
                template.description_ar = values["description"]["ar"]
            if "logo_props" in values:
                template.logo_props = values["logo_props"]
            if "draft" in values:
                if values.get("draft_rev") != template.draft_rev:
                    raise Conflict(
                        "stale_draft", {"draft_rev": template.draft_rev}, message_key="templates.stale_draft"
                    )
                template.draft = _draft(template, values["draft"])
                template.draft_rev += 1
            template.save()
        return _answer(request, template_id)

    def delete(self, request, template_id):
        user = request.user
        with transaction.atomic():
            # Who looks after the organization's settings deletes a shared template whose owner left.
            template = orphans.looked_after(user.id, template_id) or _changeable(user.id, template_id)
            # Its schedules pause, once whoever deletes it said so.
            if (count := schedules.in_use(template.id)) and request.query_params.get("pause_schedules") != "1":
                raise Conflict("used_by_schedule", {"count": count}, message_key="templates.used_by_schedule")
            schedules.template_deleted(template)
            # Nothing is recorded for a private template.
            if sharing.is_shared(template):
                audit.record("template.deleted", actor=user, target_id=template.id)
            template.delete()
        return Response(status=204)


class SharingView(PzAPIView):
    access_rule = "signed_in"

    def put(self, request, template_id):
        user = request.user
        body = Sharing(data=request.data)
        if not body.is_valid():
            codes = serializers.ValidationError(body.errors).get_codes()
            fields = {key: _first_problem(inner) for key, inner in codes.items()}
            raise Invalid("invalid_audience", {"fields": fields}, message_key="templates.invalid_audience")
        values = body.validated_data
        wanted = [(place["kind"], place.get("id")) for place in values["places"]]
        # Audiences are written only inside a change.
        with changes.change(user), transaction.atomic():
            template = _changeable(user.id, template_id)
            sharing.share(user, template, values["audience"], wanted)
        return _answer(request, template_id)


class DuplicateView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, template_id):
        user = request.user
        source = sharing.get_for(user.id, template_id)
        # Whoever may change it copies its draft; everybody else what they may read, the published version.
        if sharing.can_change(user.id, source) and source.draft is not None:
            payload = source.draft
        elif source.current_version:
            payload = source.current_version.payload
        else:
            payload = empty_payload(source.kind)
        names = (
            source.name_en and i18n.t("templates.copy_of", "en", name=source.name_en)[:255],
            source.name_ar and i18n.t("templates.copy_of", "ar", name=source.name_ar)[:255],
        )
        template = Template.objects.create(
            kind=source.kind,
            name_en=names[0],
            name_ar=names[1],
            description_en=source.description_en,
            description_ar=source.description_ar,
            logo_props=source.logo_props,
            owner=user,
            draft=payload,
        )
        return _answer(request, template.id, status=201)


audit.register_action("template.example_hidden", "template", keys=("example",))
audit.register_action("template.example_shown", "template", keys=("example",))


class Hidden(serializers.Serializer):
    hidden = serializers.BooleanField()


class HiddenView(PzAPIView):
    """`PUT templates/{id}/hidden/`: hides an example from everybody, or shows it again. Its English and
    its Arabic edition are one example, so both change. A template that is no example does not exist here."""

    access_rule = ORG_SETTINGS_MANAGE

    def put(self, request, template_id):
        hidden = _checked(Hidden, request.data)["hidden"]
        with transaction.atomic():
            key = (
                Template.objects.filter(id=template_id).exclude(example_key=None).values_list("example_key", flat=True)
            )
            if not (key := key.first()):
                raise NotFound()
            name = key.rsplit(":", 1)[0]
            editions = list(
                Template.objects.select_for_update().filter(example_key__in=[f"{name}:{one}" for one in ("en", "ar")])
            )
            changed = [one for one in editions if (one.hidden_at is not None) != hidden]
            for one in changed:
                one.hidden_at = timezone.now() if hidden else None
                one.save(update_fields=["hidden_at", "updated_at"])
            if changed:
                action = "template.example_hidden" if hidden else "template.example_shown"
                audit.record(action, actor=request.user, target_id=template_id, after={"example": name})
        return Response({"id": template_id, "hidden": hidden})


class PublishView(PzAPIView):
    """`POST templates/{id}/publish/`: the draft becomes the next version, once nothing in it needs a correction. A
    version is never changed afterwards, so what was made from it can always be traced to what it said."""

    access_rule = "signed_in"

    def post(self, request, template_id):
        user, locale = request.user, i18n.current_locale()
        with transaction.atomic():
            template = _changeable(user.id, template_id)
            if template.draft is None:
                raise Conflict("nothing_to_publish", message_key="templates.nothing_to_publish")
            if problems := payload.validate(template.draft, template.kind):
                raise Invalid(
                    "template_has_problems",
                    {"problems": [problem.as_json(locale) for problem in problems]},
                    message_key="templates.template_has_problems",
                )
            last = template.versions.aggregate(last=Max("number"))["last"] or 0
            version = TemplateVersion.objects.create(
                template=template,
                number=last + 1,
                format=payload.FORMAT,
                payload=template.draft,
                counts=payload.counts(template.draft),
                published_by=user,
            )
            template.current_version = version
            template.draft = None
            template.draft_rev += 1
            template.save(update_fields=["current_version", "draft", "draft_rev", "updated_at"])
        return Response({"version": {"number": version.number, "published_at": version.published_at}}, status=201)


class VersionsView(PzAPIView):
    """`GET templates/{id}/versions/`, newest first, for whoever may change the template and so restore one."""

    access_rule = "signed_in"

    def get(self, request, template_id):
        user_id = request.user.id
        template = sharing.get_for(user_id, template_id)
        if not sharing.can_change(user_id, template):
            raise NotFound()
        versions = template.versions.select_related("published_by").order_by("-number")
        return Response(
            {
                "results": [
                    {
                        "number": version.number,
                        "published_at": version.published_at,
                        "published_by": version.published_by
                        and {"id": version.published_by.id, "display_name": version.published_by.display_name},
                        "counts": version.counts,
                        "current": version.id == template.current_version_id,
                    }
                    for version in versions
                ]
            }
        )


class Restore(serializers.Serializer):
    # Given, it guards a draft that someone else saved since the editor read it.
    draft_rev = serializers.IntegerField(required=False, min_value=0)


class RestoreView(PzAPIView):
    """`POST templates/{id}/versions/{n}/restore/`: an earlier version becomes the draft, to be published again."""

    access_rule = "signed_in"

    def post(self, request, template_id, version):
        values = _checked(Restore, request.data)
        with transaction.atomic():
            template = _changeable(request.user.id, template_id)
            found = template.versions.filter(number=version).first()
            if found is None:
                raise NotFound()
            if "draft_rev" in values and values["draft_rev"] != template.draft_rev:
                raise Conflict("stale_draft", {"draft_rev": template.draft_rev}, message_key="templates.stale_draft")
            try:
                template.draft = payload.upgrade(copy.deepcopy(found.payload))
            except payload.NewerFormat:
                raise Conflict("newer_format", message_key="templates.problem.newer_format") from None
            template.draft_rev += 1
            template.save(update_fields=["draft", "draft_rev", "updated_at"])
        return _answer(request, template_id)
