# SPDX-License-Identifier: AGPL-3.0-only

"""Which addresses the AI server may have.

An org admin types the address and our server opens it, so it must not lead to the server itself or to the page where
a cloud provider hands out credentials.
"""

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

# Cloud credentials at an address that is not link-local: AWS over IPv6, and Alibaba.
METADATA = {ipaddress.ip_address("fd00:ec2::254"), ipaddress.ip_address("100.100.100.200")}


@dataclass(frozen=True)
class AddressInfo:
    ok: bool
    public: bool = False
    # not_http, with_password, not_found, this_server or not_allowed
    reason: str = ""
    addresses: tuple = ()


def _refusal(ip):
    if ip.is_loopback or ip.is_unspecified:
        return "this_server"
    if ip.is_link_local or ip.is_multicast or ip in METADATA:
        return "not_allowed"
    return ""


def check_host(host, port):
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        return AddressInfo(False, reason="not_found")
    ips = []
    for *_, sockaddr in found:
        ip = ipaddress.ip_address(sockaddr[0].partition("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if reason := _refusal(ip):
            return AddressInfo(False, reason=reason)
        ips.append(ip)
    return AddressInfo(True, public=any(ip.is_global for ip in ips), addresses=tuple(dict.fromkeys(map(str, ips))))


def check(url):
    try:
        parts = urlsplit(url.strip())
        host, port = parts.hostname, parts.port
    except ValueError:
        return AddressInfo(False, reason="not_http")
    if parts.scheme not in ("http", "https") or not host:
        return AddressInfo(False, reason="not_http")
    if "@" in parts.netloc:
        # It would be shown on the settings page and written to the audit log.
        return AddressInfo(False, reason="with_password")
    return check_host(host, port or (443 if parts.scheme == "https" else 80))
