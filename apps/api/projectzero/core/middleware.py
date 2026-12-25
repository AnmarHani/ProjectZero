# SPDX-License-Identifier: AGPL-3.0-only

from ipaddress import ip_address

from django.conf import settings

from projectzero.core.errors import Invalid, error_response


class TrustedProxyMiddleware:
    """Works out which address a request comes from, and sets `request.pz_client_ip`.

    Plane believes the first address in `X-Forwarded-For`, which the visitor can write. Here only the proxies named
    in `TRUSTED_PROXIES` are believed, and the header is reduced to the one address that is left.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        meta = request.META
        sender = meta.get("REMOTE_ADDR", "")
        client = sender
        if _is_trusted(sender):
            # Each proxy adds the address it was called from at the end, so read from the end.
            for hop in reversed(meta.get("HTTP_X_FORWARDED_FOR", "").split(",")):
                address = _parse(hop)
                if address is None:
                    break
                client = str(address)
                if not _is_trusted(client):
                    break
        else:
            meta.pop("HTTP_X_FORWARDED_PROTO", None)
        if client:
            meta["HTTP_X_FORWARDED_FOR"] = client
        else:
            meta.pop("HTTP_X_FORWARDED_FOR", None)
        request.pz_client_ip = client
        return self.get_response(request)


def _parse(text):
    try:
        address = ip_address(text.strip())
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def _is_trusted(text):
    address = _parse(text)
    return address is not None and any(address in network for network in settings.TRUSTED_PROXIES)


# Deeper than anybody writes JSON. Python reads it on the stack of the thread, which is short.
DEEPEST = 100
# They answer in the form of their own standards, and refuse such JSON themselves.
_OWN_FORMS = ("/api/mcp", "/api/pz/connect/", "/api/pz/automation/hooks/")
_OPEN, _CLOSE, _QUOTE, _ESCAPE = frozenset(b"[{"), frozenset(b"]}"), ord('"'), ord("\\")


def too_deep(body):
    """Whether JSON is nested deeper than `DEEPEST`. Brackets in a text do not count."""
    if body.count(b"[") + body.count(b"{") <= DEEPEST:
        return False
    depth, in_text, escaped = 0, False, False
    for mark in body:
        if in_text:
            escaped, in_text = not escaped and mark == _ESCAPE, escaped or mark != _QUOTE
        elif mark == _QUOTE:
            in_text = True
        elif mark in _OPEN:
            depth += 1
            if depth > DEEPEST:
                return True
        elif mark in _CLOSE:
            depth -= 1
    return False


class DeepJsonMiddleware:
    """Refuses JSON that is nested too deep, before any view reads it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_ours = not request.path_info.startswith(_OWN_FORMS)
        if is_ours and request.content_type == "application/json" and too_deep(request.body):
            return error_response(Invalid(details={"fields": {"body": ["too_deep"]}}), request)
        return self.get_response(request)
