# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.ai.assistant import help_center
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView

LONGEST_SEARCH = 200


class HelpView(PzAPIView):
    """The groups of the help center, or with `?q=` the texts that fit."""

    access_rule = "signed_in"

    def get(self, request):
        if typed := request.query_params.get("q", "").strip()[:LONGEST_SEARCH]:
            return Response({"results": help_center.search(request.user, typed)})
        return Response({"groups": help_center.shown(request.user)})


class HelpArticleView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request, key):
        return Response(help_center.article(request.user, key))


pz_urlpatterns = [
    pz_path("help/", HelpView.as_view(), "help"),
    pz_path("help/<slug:key>/", HelpArticleView.as_view(), "help-article"),
]
