# SPDX-License-Identifier: AGPL-3.0-only


class TrustedProxyMiddleware:
    """Will accept forwarded visitor addresses only from named proxies (TK-016). Passes everything through for now."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)
