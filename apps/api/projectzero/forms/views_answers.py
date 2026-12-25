# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import audit, i18n
from projectzero.core.errors import Invalid, NotFound
from projectzero.core.views import PzAPIView, page_size
from projectzero.forms import access, export, files, forms, summary
from projectzero.forms.definition import ID_ONLY
from projectzero.items import exports
from projectzero.items.views.exports import NOT_IN_A_FILE_NAME


class Filters(serializers.Serializer):
    question = serializers.RegexField(ID_ONLY, required=False)
    value = serializers.CharField(max_length=100, required=False, allow_blank=True)
    to = serializers.DateField(required=False)
    q = serializers.CharField(max_length=100, required=False, allow_blank=True)
    offset = serializers.IntegerField(required=False, min_value=0, max_value=10**6)
    format = serializers.ChoiceField(exports.FORMATS, required=False)

    def get_fields(self):
        # A word of Python, so it cannot be written above.
        return super().get_fields() | {"from": serializers.DateField(required=False)}


def _filters(request):
    given = Filters(data=request.query_params.dict() if request.method == "GET" else request.data)
    given.is_valid(raise_exception=True)
    return given.validated_data


class SummaryView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id):
        return Response(summary.of(access.get_for(request.user.id, form_id)))


class AnswerCountView(PzAPIView):
    """Asked again and again while somebody looks at the answers."""

    access_rule = "signed_in"

    def get(self, request, form_id):
        return Response({"count": access.get_for(request.user.id, form_id).answers.count()})


class AnswersView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id):
        """`cursor` is how many answers come before, like `offset`, for whoever goes through page by page."""
        filters, cursor = _filters(request), request.query_params.get("cursor") or ""
        start = int(cursor) if cursor.isdecimal() else filters.get("offset", 0)
        size = page_size(request, summary.A_PAGE)
        found = summary.rows(access.get_for(request.user.id, form_id), filters, start, size)
        more = not found["hidden"] and found["count"] > start + size
        return Response(found | {"next_cursor": str(start + size) if more else None})

    def delete(self, request, form_id):
        """All of them."""
        with transaction.atomic():
            form = access.get_for(request.user.id, form_id, lock=True, change=True)
            forms.delete_answers(form, request.user)
        return Response(status=204)


class AnswerView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id, answer_id):
        return Response(summary.one(access.get_for(request.user.id, form_id), answer_id))

    def delete(self, request, form_id, answer_id):
        with transaction.atomic():
            form = access.get_for(request.user.id, form_id, lock=True, change=True)
            if not forms.delete_answers(form, request.user, [answer_id]):
                raise NotFound()
        return Response(status=204)


class AnswersExportView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, form_id):
        filters = _filters(request)
        if "format" not in filters:
            raise Invalid()
        form = access.get_for(request.user.id, form_id)
        built = export.build(form, filters, filters["format"], i18n.locale_of(request.user))
        content, content_type, extension = exports.write(built, filters["format"])
        with transaction.atomic():
            audit.record(
                "form.answers_exported",
                actor=request.user,
                target_id=form.id,
                after={"rows": built.count, "format": filters["format"]},
            )
        name = NOT_IN_A_FILE_NAME.sub(" ", built.name).strip() or "answers"
        today = timezone.localdate(timezone=exports.org_zone()).isoformat()
        return HttpResponse(
            content,
            content_type=content_type,
            headers={
                "Content-Disposition": content_disposition_header(True, f"{name} {today}.{extension}"),
                "Cache-Control": "no-store",
            },
        )


class AnswerFileView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, form_id, file_id):
        form = access.get_for(request.user.id, form_id)
        row = form.files.exclude(answer=None).select_related("asset").filter(id=file_id).first()
        if row is None:
            raise NotFound()
        return files.answer_with(row.asset, row.name)
