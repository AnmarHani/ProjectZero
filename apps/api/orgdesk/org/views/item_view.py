# SPDX-License-Identifier: AGPL-3.0-only

"""One item of a project to read, in the shape of Plane's item page.

It is made for emergency access. Who reads through it can ask Plane for nothing else of the project, so names stand
beside the IDs here, and whatever belongs to the project and not to this item is left out.
"""

from uuid import UUID

from django.utils import timezone
from rest_framework.response import Response

from orgdesk.core import hooks
from orgdesk.core.errors import NotFound
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, emergency
from orgdesk.org.access import plane_filters
from plane.app.serializers import (
    IssueActivitySerializer,
    IssueCommentSerializer,
    IssueDetailSerializer,
    UserLiteSerializer,
)
from plane.app.serializers.issue import LabelLiteSerializer
from plane.db.models import FileAsset, Issue, IssueActivity, IssueComment
from plane.settings.storage import S3Storage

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


class ItemView(OdAPIView):
    access_rule = "custom"

    def get(self, request, number):
        issue = emergency.find(number)
        lent = issue and emergency.use(request.user, issue)
        if not issue or not (lent or access.can_open(request.user.id, issue.id)):
            raise NotFound()
        files = _files(request, issue, lent and lent.expires_at)
        # What `orgdesk.items` keeps of the item. It is read only here for an item that is lent out.
        fields = hooks.call("item_page_fields", request.user.id, issue, default={"fields": [], "values": {}})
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
            "activity": _activity(request.user, issue),
            "od": {
                "number": emergency.number_of(issue),
                "read_only": True,
                # None for who may open the item in Plane as well.
                "access": lent and {"reason": lent.reason, "expires_at": lent.expires_at},
                **fields,
                "meeting": hooks.call("item_page_meeting", issue),
            },
        }
        return Response(item)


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


def _files(request, issue, until):
    """The attachments, each with a link that works without signing in, but no longer than the access."""
    found = FileAsset.objects.filter(
        issue=issue, entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT, is_uploaded=True
    )
    # Without the files of fields that the reader may not see.
    found = hooks.call("visible_files", found, request.user, default=found)
    if not found:
        return []
    storage = S3Storage(request=request)
    seconds = storage.signed_url_expiration
    if until:
        seconds = max(1, min(seconds, int((until - timezone.now()).total_seconds())))
    return [
        {
            "id": file.id,
            "issue_id": issue.id,
            "attributes": file.attributes,
            "asset_url": storage.generate_presigned_url(
                file.asset.name, expiration=seconds, disposition="attachment", filename=file.attributes.get("name")
            ),
            "created_by": file.created_by_id,
            "created_at": file.created_at,
            "updated_by": file.updated_by_id,
            "updated_at": file.updated_at,
        }
        for file in found
    ]


def _activity(user, issue):
    """As Plane lists it, see `plane/app/views/issue/activity.py`. Numbers of other items are taken out."""
    rows = (
        IssueActivity.objects.filter(issue=issue, project=issue.project_id)
        .exclude(field__in=["comment", "vote", "reaction", "draft"])
        .order_by("created_at")
        .select_related("actor")
    )
    entries = Activity(rows, many=True).data
    plane_filters.hide_private_items(entries, user)
    return hooks.call("without_hidden_files", entries, user, default=entries)
