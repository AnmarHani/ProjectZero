# SPDX-License-Identifier: AGPL-3.0-only


class RouteGateMiddleware:
    """Will refuse every route without a written decision (TK-004). Passes everything through for now."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)
