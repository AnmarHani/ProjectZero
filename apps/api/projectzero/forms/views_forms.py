# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import nullcontext

from django.db import transaction
from django.db.models import Count, Prefetch
from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from projectzero.core import audit, by_token, i18n
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.forms import access, answering, described, files, forms, google, notices, ready_made, sharing
from projectzero.forms.form_models import Form, OrgForms
from projectzero.org import changes
from projectzero.org.models import Department, Team
from projectzero.org.views.grants import Entry
from plane.utils.host import base_host

audit.register_action("org.public_forms_switched", "organization", keys=("public_forms",))

LISTS = {"edit": "edit_audience", "read": "read_audience", "answer": "audience"}


class NewForm(serializers.Serializer):
    example = serializers.ChoiceField(list(ready_made.EXAMPLES), required=False)
    description = serializers.CharField(max_length=4000, required=False)


class Sharing(serializers.Serializer):
    edit = Entry(many=True)
    read = Entry(many=True)


class FormChange(serializers.Serializer):
    draft = serializers.JSONField(required=False)
    revision = serializers.IntegerField(required=False)
    settings = sharing.Settings(required=False)
    audience = Entry(many=True, required=False)
    sharing = Sharing(required=False)
    is_open = serializers.BooleanField(required=False)
    new_address = serializers.BooleanField(required=False)
    results_shown = serializers.BooleanField(required=False)
    owner = serializers.ChoiceField(["me"], required=False)
    reason = serializers.CharField(max_length=1000, allow_blank=True, required=False)


class Invitation(serializers.Serializer):
    to = Entry(many=True, required=False)
    message = serializers.CharField(max_length=500, allow_blank=True, default="")


class Upload(serializers.Serializer):
    file = serializers.FileField()


def _with_names():
    locale = i18n.current_locale()
    for column in LISTS.values():
        yield f"{column}__entries__user"
        yield Prefetch(f"{column}__entries__team", Team.objects.labelled(locale))
        yield Prefetch(f"{column}__entries__department", Department.objects.labelled(locale))


def _entries(found):
    lines = Entry(found.entries.all(), many=True).data if found else []
    return sorted(lines, key=lambda entry: (entry["kind"], entry["label"]))


def _row(form, user_id):
    settings = sharing.of(form)
    shown = form.live.definition if form.live else form.draft
    return {
        "id": form.id,
        "name": form.name,
        "state": sharing.phase(form, form.count),
        "answers": form.count,
        "who": settings["who"],
        "anonymous": settings["anonymous"],
        "owner": form.owner and {"id": form.owner.id, "display_name": form.owner.display_name},
        "is_mine": form.owner_id == user_id,
        "can_edit": access.can_edit(user_id, form),
        "owner_gone": form.owner is None or not form.owner.is_active,
        "is_shared": bool(form.edit_audience_id or form.read_audience_id),
        "language": form.draft["language"],
        "color": shown["color"],
        "drawing": ready_made.drawing(shown),
        "updated_at": form.updated_at,
    }


def _full(form, user_id):
    """Who else works on it is told only to who may change it."""
    row = _row(form, user_id)
    lists = {name: _entries(getattr(form, column)) if row["can_edit"] else [] for name, column in LISTS.items()}
    settings = sharing.of(form)
    return row | {
        "draft": form.draft,
        "look": answering.look(form.draft),
        "revision": form.revision,
        "version": form.live.number if form.live else None,
        "is_changed": form.live is not None and form.live.definition != form.draft,
        "settings": settings,
        "lists": lists,
        "address": f"{base_host(None, is_app=True)}/f/{form.key}/",
        "public_forms": OrgForms.get().public_forms,
        "results_shown": form.results_shown,
        "reminded_at": form.reminded_at,
        "waiting": len(notices.not_yet(form)),
        "most_bytes": files.most_bytes(),
        "google": google.told(form, i18n.current_locale()),
    }


def _answer(request, form_id, status=200):
    form = access.get_for(request.user.id, form_id)
    rows = Form.objects.filter(id=form.id).select_related("owner", "live").prefetch_related(*_with_names())
    return Response(_full(rows.annotate(count=Count("answers")).get(), request.user.id), status=status)


def _checked(serializer, data):
    body = serializer(data=data)
    if not body.is_valid():
        raise Invalid(
            "invalid_settings", {"fields": body.errors and _codes(body)}, message_key="forms.invalid_settings"
        )
    return body.validated_data


def _codes(body):
    return serializers.ValidationError(body.errors).get_codes()


class FormsView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        user_id = request.user.id
        rows = access.visible_to(user_id).select_related("owner", "live")
        # Counted apart: the lists of people would multiply the answers.
        counts = dict(
            Form.objects.filter(id__in=rows.values("id")).annotate(count=Count("answers")).values_list("id", "count")
        )
        found = []
        for form in rows:
            form.count = counts[form.id]
            found.append(_row(form, user_id))
        found.sort(key=lambda row: row["updated_at"], reverse=True)
        left = [
            {"id": form.id, "name": form.name, "updated_at": form.updated_at}
            for form in access.without_owner(user_id).order_by("name", "id")
        ]
        return Response({"results": found, "without_owner": left})

    def post(self, request):
        given = _checked(NewForm, request.data)
        user, locale = request.user, i18n.locale_of(request.user)
        draft = settings = None
        if text := given.get("description"):
            if by_token.came_with_one(request):
                # The assistant writes only for people.
                raise Invalid(details={"fields": {"description": ["invalid"]}})
            draft = described.draft(user.id, locale, text)
        elif key := given.get("example"):
            draft, settings = ready_made.form(key, locale), ready_made.settings(key)
        with transaction.atomic():
            form = forms.create(user, draft)
            if settings:
                form.settings = sharing.changed(form, settings)
                form.save()
        return _answer(request, form.id, status=201)


class ExamplesView(PzAPIView):
    """What a form can start from, and whether it can be described."""

    access_rule = "signed_in"

    def get(self, request):
        locale = i18n.locale_of(request.user)
        try:
            described.settings()
            can_describe = True
        except NotFound:
            can_describe = False
        return Response({"results": ready_made.listed(locale), "can_describe": can_describe})


class FormView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id):
        return _answer(request, form_id)

    def patch(self, request, form_id):
        given = _checked(FormChange, request.data)
        user = request.user
        if "owner" in given:
            return self._take_over(request, form_id, given.get("reason"))
        lists = {"sharing", "audience"} & given.keys()
        # Audiences are written only inside a change.
        with changes.change(user, given.get("reason")) if lists else nullcontext(), transaction.atomic():
            form = access.get_for(user.id, form_id, lock=True, change=True, own="sharing" in given)
            if "draft" in given:
                if given.get("revision") != form.revision:
                    raise Conflict(
                        "changed_elsewhere", {"revision": form.revision}, message_key="forms.changed_elsewhere"
                    )
                forms.save_draft(form, given["draft"])
            if "settings" in given or "audience" in given:
                forms.change_settings(form, user, given.get("settings", {}), given.get("audience"))
            if "sharing" in given:
                forms.share(form, user, given["sharing"]["edit"], given["sharing"]["read"])
            if "is_open" in given:
                forms.switch(form, user, is_open=given["is_open"])
            if given.get("new_address"):
                forms.new_address(form)
            if "results_shown" in given:
                if given["results_shown"] and not form.results_shown:
                    notices.show_results(form)
                form.results_shown = given["results_shown"]
            form.save()
        if given.keys() == {"draft", "revision"}:
            # Saved again and again while somebody writes.
            return Response(
                {
                    "revision": form.revision,
                    "is_changed": form.live is not None and form.live.definition != form.draft,
                    "updated_at": form.updated_at,
                    "look": answering.look(form.draft),
                }
            )
        return _answer(request, form_id)

    def _take_over(self, request, form_id, reason):
        user = request.user
        with changes.change(user, reason) as ch:
            form = (
                Form.objects.select_for_update(of=("self",))
                .filter(id__in=access.without_owner(user.id).values("id"), id=form_id)
                .first()
            )
            if form is None:
                raise NotFound()
            ch.audit("form.taken_over", target_id=form.id, before={"owner": form.owner_id}, after={"owner": user.id})
            form.owner = user
            form.save()
        return _answer(request, form_id)

    def delete(self, request, form_id):
        with transaction.atomic():
            forms.delete(access.get_for(request.user.id, form_id, lock=True, own=True), request.user)
        return Response(status=204)


class FormCopyView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, form_id):
        form = forms.copy(access.get_for(request.user.id, form_id), request.user)
        return _answer(request, form.id, status=201)


class FormPublishView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, form_id):
        with transaction.atomic():
            forms.publish(access.get_for(request.user.id, form_id, lock=True, change=True), request.user)
        return _answer(request, form_id)


class FormInviteView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, form_id):
        given = _checked(Invitation, request.data)
        with changes.change(request.user):
            form = access.get_for(request.user.id, form_id, lock=True, change=True)
            told = notices.invite(form, request.user, given.get("to"), given["message"])
            form.save()
        return Response({"told": told})


class FormRemindView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, form_id):
        with transaction.atomic():
            form = access.get_for(request.user.id, form_id, lock=True, change=True)
            told = notices.remind(form, request.user)
            form.save()
        return Response({"told": told, "reminded_at": form.reminded_at})


class FormPicturesView(PzAPIView):
    access_rule = "signed_in"
    parser_classes = [MultiPartParser]

    def post(self, request, form_id):
        form = access.get_for(request.user.id, form_id, change=True)
        given = _checked(Upload, request.data)
        return Response({"id": files.add_picture(form, given["file"]).id}, status=201)


class FormPictureView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id, picture_id):
        form = access.get_for(request.user.id, form_id)
        picture = form.pictures.select_related("asset").filter(id=picture_id).first()
        if picture is None:
            raise NotFound()
        return files.answer_with(picture.asset, picture.asset.attributes["name"], shown=True)


class OrgFormsSettings(serializers.Serializer):
    public_forms = serializers.BooleanField()


class OrgFormsView(PzAPIView):
    """Whether forms may be open to people without an account."""

    access_rule = "signed_in"
    write_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response({"public_forms": OrgForms.get().public_forms})

    def put(self, request):
        wanted = _checked(OrgFormsSettings, request.data)["public_forms"]
        with transaction.atomic():
            row = OrgForms.get()
            if row.public_forms != wanted:
                before, row.public_forms = row.public_forms, wanted
                row.save()
                audit.record(
                    "org.public_forms_switched",
                    actor=request.user,
                    target_id=row.id,
                    before={"public_forms": before},
                    after={"public_forms": wanted},
                )
        return Response({"public_forms": wanted})
