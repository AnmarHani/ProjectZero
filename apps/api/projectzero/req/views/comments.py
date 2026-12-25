# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict

from django.db.models.functions import Lower
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import people
from projectzero.req import actions, activity, audience, detail, rows, visibility
from projectzero.req.content import files
from projectzero.req.content.comments import PRIVATE
from projectzero.req.service import comments

MOST_OFFERED = 20


class Choice(serializers.BooleanField):
    """Has to be made. The framework takes a missing one in a form for "no", which would make a note public."""

    default_empty_html = serializers.empty


class ChangedComment(serializers.Serializer):
    body = serializers.CharField()
    # The IDs of its files, all of them.
    files = serializers.ListField(child=serializers.UUIDField(), max_length=files.MOST_FILES, default=())


class NewComment(ChangedComment):
    private = Choice()


class Search(serializers.Serializer):
    q = serializers.CharField(default="", allow_blank=True)
    private = serializers.BooleanField(default=False)


def _rows(found, user):
    """Comments of one request that the person may read."""
    found = list(found)
    held = defaultdict(list)
    for file in files.with_comments(found):
        held[file.comment_id].append(files.shown(file))
    return [_row(comment, user, held[comment.id]) for comment in found]


def _row(comment, user, held):
    """In the shape of Plane's comments."""
    actor = comment.actor
    return {
        "id": comment.id,
        "comment_html": comment.comment_html,
        "comment_stripped": comment.comment_stripped,
        "access": comment.access,
        "actor": comment.actor_id,
        "actor_detail": actor and {**rows.person(actor), "avatar_url": actor.avatar_url},
        "created_at": comment.created_at,
        "updated_at": comment.updated_at,
        "edited_at": comment.edited_at,
        "issue": comment.issue_id,
        "project": comment.project_id,
        "pz": {
            "private": comment.access == PRIVATE,
            "files": held,
            # Until then whoever wrote it may change or delete it.
            "changeable_until": comment.created_at + comments.CHANGEABLE if comment.actor_id == user.id else None,
        },
    }


class CommentsView(PzAPIView):
    access_rule = "custom"

    def get(self, request, request_id):
        found = detail.find(request.user.id, str(request_id))
        visibility.lent(request.user, found, part=True)
        said = comments.list(request.user.id, found).select_related("actor__avatar_asset")
        return Response({"results": _rows(said, request.user)})

    def post(self, request, request_id):
        # Before the body is read: whoever may not open the request is not told what is wrong with the body.
        detail.find(request.user.id, str(request_id))
        body = NewComment(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        made = comments.add(request.user, request_id, wanted["body"], wanted["private"], wanted["files"])
        return Response(_rows([made], request.user)[0], status=201)


class CommentView(PzAPIView):
    access_rule = "custom"

    def patch(self, request, request_id, comment_id):
        detail.find(request.user.id, str(request_id))
        body = ChangedComment(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        changed = comments.edit(request.user, request_id, comment_id, wanted["body"], wanted["files"])
        return Response(_rows([changed], request.user)[0])

    def delete(self, request, request_id, comment_id):
        comments.delete(request.user, request_id, comment_id)
        return Response(status=204)


class MentionsView(PzAPIView):
    """Whom a comment on this request can name: only those who will read it."""

    access_rule = "custom"

    def get(self, request, request_id):
        found = detail.find(request.user.id, str(request_id))
        wanted = Search(data=request.query_params)
        wanted.is_valid(raise_exception=True)
        private = wanted.validated_data["private"]
        comments.check_writer(request.user.id, found, private)
        readers = audience.of(found, private=private) - {request.user.id}
        named = people.active().filter(id__in=readers, display_name__icontains=wanted.validated_data["q"])
        named = named.order_by(Lower("display_name"), "id")[:MOST_OFFERED]
        return Response({"results": [rows.person(user) for user in named]})


class ActivityView(PzAPIView):
    access_rule = "custom"

    def get(self, request, request_id):
        found = detail.find(request.user.id, str(request_id))
        visibility.lent(request.user, found, part=True)
        return Response({"results": activity.of(found, request.user.id)})


@actions.provider
def _actions(request, user_id, lines):
    found = {"comment"} if comments.may_comment(request, lines) else set()
    return found | ({"private_note"} if comments.may_see_private(user_id, request, lines) else set())


@detail.register_pz
def _count(requests, user_id):
    """Of those that the reader may read. Nowhere else: in a list the number would tell that there are notes."""
    return {request.pk: {"comment_count": comments.list(user_id, request).count()} for request in requests}
