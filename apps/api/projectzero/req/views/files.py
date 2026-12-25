# SPDX-License-Identifier: AGPL-3.0-only

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.req import actions, detail, rows, visibility
from projectzero.req.content import files as stored
from projectzero.req.service import comments, files


class NewFile(serializers.Serializer):
    name = serializers.CharField()
    size = serializers.IntegerField(min_value=1)
    # The question that it answers.
    field_id = serializers.UUIDField(default=None, allow_null=True)
    comment = serializers.BooleanField(default=False)


class FilesView(PzAPIView):
    access_rule = "custom"

    def post(self, request, request_id):
        """Says where to send a file. Nobody sees it before `FileView.post`."""
        detail.find(request.user.id, str(request_id))
        body = NewFile(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        field_id = wanted["field_id"] and str(wanted["field_id"])
        file = files.begin(request.user, request_id, wanted["name"], wanted["size"], field_id, wanted["comment"])
        return Response({"file": stored.shown(file), "upload": stored.upload_address(file, request)}, status=201)


class FileView(PzAPIView):
    access_rule = "custom"

    def get(self, request, request_id, file_id):
        """The rule is asked at every download, and there is no other address for the file. It is never shown as a
        page of ours, whatever is in it."""
        found = detail.find(request.user.id, str(request_id))
        file, content = files.open(request.user.id, found, file_id)
        visibility.lent(request.user, found)
        response = HttpResponse(content, content_type=stored.MIME)
        response["Content-Disposition"] = content_disposition_header(True, file.attributes["name"])
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, request_id, file_id):
        """The browser has sent it to the storage."""
        return Response(stored.shown(files.finish(request.user, request_id, file_id)))

    def delete(self, request, request_id, file_id):
        files.remove(request.user, request_id, file_id)
        return Response(status=204)


@actions.provider
def _actions(request, user_id, lines):
    return {"add_file"} if comments.may_comment(request, lines) else set()


@detail.register_pz
def _on_its_page(requests, user_id):
    """Those on the request itself. The files of its answers and comments stand there."""
    return {
        request.pk: {
            "files": [
                stored.shown(file)
                | {
                    "by": rows.person(file.created_by),
                    "at": file.created_at,
                    "removable_until": file.created_at + comments.CHANGEABLE if file.created_by_id == user_id else None,
                }
                for file in files.on_request(user_id, request)
            ],
            "file_limits": stored.limits(),
        }
        for request in requests
    }
