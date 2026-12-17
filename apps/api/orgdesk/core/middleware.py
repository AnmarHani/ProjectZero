# SPDX-License-Identifier: AGPL-3.0-only

from ipaddress import ip_address

from django.conf import settings


class TrustedProxyMiddleware:
    """Works out which address a request comes from, and sets `request.od_client_ip`.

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
        request.od_client_ip = client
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
