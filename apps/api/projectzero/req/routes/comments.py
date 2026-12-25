# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.comments import ActivityView, CommentsView, CommentView, MentionsView

pz_urlpatterns = [
    pz_path("requests/<uuid:request_id>/comments/", CommentsView.as_view(), "request-comments"),
    pz_path("requests/<uuid:request_id>/comments/<uuid:comment_id>/", CommentView.as_view(), "request-comment"),
    pz_path("requests/<uuid:request_id>/mentions/", MentionsView.as_view(), "request-mentions"),
    pz_path("requests/<uuid:request_id>/activity/", ActivityView.as_view(), "request-activity"),
]
