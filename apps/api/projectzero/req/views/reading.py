# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.req import rows


class Page(serializers.Serializer):
    # How many rows come before this page.
    cursor = serializers.IntegerField(min_value=0, max_value=10**9, default=0)
    per_page = serializers.IntegerField(min_value=1, max_value=100, default=50)


def page_of(found, request, shape=rows.rows):
    """`{results, next_cursor}` as the address asks for it. There is no next cursor on the last page.
    `shape(found, user_id)` makes the rows, of requests unless something else is listed."""
    page = Page(data=request.query_params)
    page.is_valid(raise_exception=True)
    start, end = page.validated_data["cursor"], page.validated_data["cursor"] + page.validated_data["per_page"]
    found = shape(found[start : end + 1], request.user.id)
    has_more = len(found) > end - start
    return Response({"results": found[: end - start], "next_cursor": str(end) if has_more else None})


class MyRequestsView(PzAPIView):
    """What the caller asked for, drafts included."""

    access_rule = "self"

    def get(self, request):
        return page_of(rows.mine(request.user.id), request)
