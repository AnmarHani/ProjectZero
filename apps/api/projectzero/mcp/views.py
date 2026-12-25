# SPDX-License-Identifier: AGPL-3.0-only

from django.http import HttpResponse, JsonResponse

from projectzero.core.errors import PzError
from projectzero.core.views import PzAPIView
from projectzero.mcp import protocol
from projectzero.mcp.server import Server

LIMIT_KB = 1024


class AgentsView(PzAPIView):
    """Whoever comes here has a token: `projectzero.org.tokens.signin` lets nobody else in."""

    access_rule = "signed_in"

    def post(self, request):
        body = request._request.body
        if len(body) > LIMIT_KB * 1024:
            raise PzError("message_too_large", 413, {"limit": LIMIT_KB}, message_key="mcp.message_too_large")
        status, message = protocol.handle(body, request.headers, Server(request))
        answer = HttpResponse(status=status) if message is None else JsonResponse(message, status=status)
        answer["Cache-Control"] = "no-store"
        return answer
