# SPDX-License-Identifier: AGPL-3.0-only

"""One item of a project to read, in the shape of Plane's item page.

It is made for emergency access. Who reads through it can ask Plane for nothing else of the project, so names stand
beside the IDs here, and whatever belongs to the project and not to this item is left out.
"""

from uuid import UUID

from django.contrib.auth.models import AnonymousUser
from rest_framework.response import Response

from projectzero.core import hooks
from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.org import access, emergency
from projectzero.org.access import plane_filters
from projectzero.org.views import item_media
from plane.app.serializers import (
    IssueActivitySerializer,
    IssueCommentSerializer,
    IssueDetailSerializer,
    UserLiteSerializer,
)
from plane.app.serializers.issue import LabelLiteSerializer
from plane.db.models import Issue, IssueActivity, IssueComment

FIELDS = (
    *("id", "name", "description_html", "state_id", "priority", "start_date", "target_date", "completed_at"),
    *("archived_at", "sequence_id", "project_id", "created_at", "created_by", "updated_at", "updated_by"),
)
# The last two leave out the items that the reader cannot open (patch P8).
EXPANDED = ("state", "issue_link", "issue_relation", "issue_related")


class Comment(IssueCommentSerializer):
    class Meta(IssueCommentSerializer.Meta):
        fields = (
            *("id", "actor", "actor_detail", "comment_html", "comment_reactions"),
            *("created_at", "updated_at", "edited_at"),
        )


class Activity(IssueActivitySerializer):
    class Meta(IssueActivitySerializer.Meta):
        fields = (
            *("id", "issue", "actor", "actor_detail", "verb", "field", "old_value", "new_value"),
            *("old_identifier", "new_identifier", "epoch", "created_at"),
        )


class ItemView(PzAPIView):
    access_rule = "custom"

    def get(self, request, number):
        issue = emergency.find(number)
        if not issue:
            raise NotFound()
        if "picture" in request.query_params or "attachment" in request.query_params:
            return item_media.media(request, issue)
        lent = emergency.use(request.user, issue)
        if not (lent or access.can_open(request.user.id, issue.id)):
            raise NotFound()
        files = item_media.files(request, issue, lent)
        # What `projectzero.items` keeps of the item. It is read only here for an item that is lent out.
        fields = hooks.call(
            "item_page_fields", request.user.id, issue, bool(lent), default={"fields": [], "values": {}}
        )
        item = _item(request.user, issue) | {
            "issue_attachments": files,
            "attachment_count": len(files),
            "comments": Comment(
                IssueComment.objects.filter(issue=issue)
                .order_by("created_at")
                .select_related("actor")
                .prefetch_related("comment_reactions__actor"),
                many=True,
            ).data,
            "activity": _activity(request.user, issue, lent),
            "pz": {
                "number": emergency.number_of(issue),
                "read_only": True,
                # None for who may open the item in Plane as well.
                "access": lent and {"reason": lent.reason, "expires_at": lent.expires_at},
                **fields,
                "meeting": hooks.call("item_page_meeting", issue),
            },
        }
        return Response(item, headers={"Cache-Control": "private, no-store"})


def _item(user, issue):
    item = IssueDetailSerializer(issue, fields=FIELDS, expand=EXPANDED).data
    labels = [row.label for row in issue.label_issue.select_related("label")]
    assignees = [row.assignee for row in issue.issue_assignee.select_related("assignee")]
    type, sub_items = issue.type, Issue.issue_objects.filter(parent=issue)
    return item | {
        "state": item["state"] and _with_arabic("state", [item["state"]])[0],
        "parent_id": next(iter(plane_filters.visible_ids([issue.parent_id], user)), None),
        "sub_issues_count": plane_filters.visible_issues(sub_items, user).count(),
        "link_count": len(item["issue_link"]),
        "label_ids": [label.id for label in labels],
        "labels": _with_arabic("label", LabelLiteSerializer(labels, many=True).data),
        "assignee_ids": [person.id for person in assignees],
        "assignees": UserLiteSerializer(assignees, many=True).data,
        "type_id": issue.type_id,
        "type": type and {"id": type.id, "name": type.name, "logo_props": type.logo_props},
    }


def _with_arabic(kind, rows):
    names = hooks.call("second_names", kind, [row["id"] for row in rows], default={})
    return [{**row, "name_ar": names.get(UUID(str(row["id"])), "")} for row in rows]


def _activity(user, issue, lent):
    """As Plane lists it, see `plane/app/views/issue/activity.py`. Numbers of other items are taken out."""
    rows = (
        IssueActivity.objects.filter(issue=issue, project=issue.project_id)
        .exclude(field__in=["comment", "vote", "reaction", "draft"])
        .order_by("created_at")
        .select_related("actor")
    )
    entries = Activity(rows, many=True).data
    plane_filters.hide_private_items(entries, user)
    return hooks.call("without_hidden_files", entries, AnonymousUser() if lent else user, default=entries)
