# SPDX-License-Identifier: AGPL-3.0-only

"""The addresses behind the link of a form. Nobody has to be signed in, so they say nothing but what the form shows, and
whoever may not answer learns nothing: not that there is a form, not that there was one."""

from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from projectzero.core.errors import Invalid, NotFound, PzError
from projectzero.core.views import PzAPIView
from projectzero.forms import answering, files, proof, sharing
from projectzero.forms.definition import ID_ONLY


class Visitors(AnonRateThrottle):
    """Many people of one office open a form at the same time, and share an address."""

    scope = "pz_forms"
    rate = "240/minute"


class Sent(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    values = serializers.DictField()
    # What the page has said is kept of the person.
    keeps = serializers.CharField()
    seconds = serializers.IntegerField(min_value=0, max_value=7 * 24 * 3600, required=False)
    copy = serializers.BooleanField(default=False)
    proof = serializers.JSONField(required=False, allow_null=True)
    fax = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)


class Upload(serializers.Serializer):
    question = serializers.RegexField(ID_ONLY)
    file = serializers.FileField()


class PublicView(PzAPIView):
    access_rule = "open"
    throttle_classes = [Visitors]

    def throttled(self, request, wait):
        raise PzError("too_many", 429, message_key="forms.too_many")

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["X-Robots-Tag"] = "noindex, nofollow"
        response.setdefault("Cache-Control", "no-store")
        return response


class PublicFormView(PublicView):
    def get(self, request, form_key):
        return Response(answering.page(form_key, request.user))


class ChallengeView(PublicView):
    def get(self, request, form_key):
        form = sharing.find(form_key, request.user)
        if sharing.phase(form) != "open":
            raise NotFound()
        return Response(proof.ask(form.id))


class SendView(PublicView):
    def post(self, request, form_key):
        told = answering.send(form_key, request.user, request._request.pz_client_ip, self._body(request))
        return Response(told, status=201)

    def put(self, request, form_key):
        return Response(answering.change(form_key, request.user, self._body(request)))

    def _body(self, request):
        body = Sent(data=request.data)
        if not body.is_valid():
            raise Invalid("invalid_answers", {"questions": {}}, message_key="forms.invalid_answers")
        return body.validated_data


class SendFileView(PublicView):
    """Only of somebody who is signed in, and only for a question that asks for a file."""

    parser_classes = [MultiPartParser]

    def post(self, request, form_key):
        body = Upload(data=request.data)
        body.is_valid(raise_exception=True)
        form, item = answering.question_for_file(form_key, request.user, body.validated_data["question"])
        row = files.add_file(form, item, request.user, body.validated_data["file"])
        return Response({"id": row.id, "name": row.name}, status=201)


class PublicPictureView(PublicView):
    def get(self, request, form_key, picture_id):
        picture = answering.picture(form_key, request.user, picture_id)
        return files.answer_with(picture.asset, picture.asset.attributes["name"], shown=True)
