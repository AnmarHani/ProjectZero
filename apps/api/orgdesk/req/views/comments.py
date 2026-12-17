# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.req import actions, detail
from orgdesk.req.content.comments import PRIVATE
from orgdesk.req.service import comments


class Choice(serializers.BooleanField):
    """Has to be made. The framework takes a missing one in a form for "no", which would make a note public."""

    default_empty_html = serializers.empty


class NewComment(serializers.Serializer):
    body = serializers.CharField()
    private = Choice()


def _row(comment):
    """In the shape of Plane's comments."""
    actor = comment.actor
    return {
        "id": comment.id,
        "comment_html": comment.comment_html,
        "comment_stripped": comment.comment_stripped,
        "access": comment.access,
        "actor": comment.actor_id,
        "actor_detail": actor and {"id": actor.id, "display_name": actor.display_name, "avatar_url": actor.avatar_url},
        "created_at": comment.created_at,
        "updated_at": comment.updated_at,
        "issue": comment.issue_id,
        "project": comment.project_id,
        "od": {"private": comment.access == PRIVATE},
    }


class CommentsView(OdAPIView):
    access_rule = "custom"

    def get(self, request, request_id):
        found = comments.list(request.user.id, detail.find(request.user.id, str(request_id)))
        return Response({"results": [_row(comment) for comment in found.select_related("actor__avatar_asset")]})

    def post(self, request, request_id):
        # Before the body is read: whoever may not open the request is not told what is wrong with the body.
        detail.find(request.user.id, str(request_id))
        body = NewComment(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(_row(comments.add(request.user, request_id, **body.validated_data)), status=201)


@actions.provider
def _actions(request, user_id, lines):
    found = {"comment"} if comments.may_comment(request, lines) else set()
    return found | ({"private_note"} if comments.may_see_private(user_id, request, lines) else set())


@detail.register_od
def _count(requests, user_id):
    """Of those that the reader may read. Nowhere else: in a list the number would tell that there are notes."""
    return {request.pk: {"comment_count": comments.list(user_id, request).count()} for request in requests}
