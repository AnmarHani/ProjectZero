# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.test import RequestFactory

from projectzero.core.middleware import TrustedProxyMiddleware
from projectzero.settings import networks
from plane.utils.ip_address import get_client_ip

pytestmark = [pytest.mark.unit, pytest.mark.feature("network")]

CADDY, BALANCER, VISITOR = "172.30.93.4", "10.0.0.5", "203.0.113.9"


@pytest.fixture(autouse=True)
def proxies(settings):
    settings.TRUSTED_PROXIES = networks("10.0.0.0/8 172.30.93.0/24 fd00::/8")
    settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


def through(sender, forwarded=None, **headers):
    if forwarded is not None:
        headers["HTTP_X_FORWARDED_FOR"] = forwarded
    return TrustedProxyMiddleware(lambda request: request)(RequestFactory().get("/", REMOTE_ADDR=sender, **headers))


@pytest.mark.parametrize(
    ("sender", "forwarded", "client"),
    [
        (VISITOR, None, VISITOR),
        (CADDY, None, CADDY),
        (CADDY, VISITOR, VISITOR),
        (CADDY, f"{VISITOR}, {BALANCER}", VISITOR),
        # The visitor wrote the first address.
        (CADDY, f"1.1.1.1, {VISITOR}, {BALANCER}", VISITOR),
        (CADDY, f"{BALANCER}, {VISITOR}, {BALANCER}", VISITOR),
        (VISITOR, "1.1.1.1", VISITOR),
        (VISITOR, BALANCER, VISITOR),
        ("fd00::4", "2001:db8::9, fd00::5", "2001:db8::9"),
        (f"::ffff:{CADDY}", f"::ffff:{VISITOR}", VISITOR),
        # Nothing before a part that is not an address can be believed.
        (CADDY, f"{VISITOR}, unknown, {BALANCER}", BALANCER),
        (CADDY, "<script>", CADDY),
        (CADDY, "", CADDY),
        # Someone inside the trusted range.
        (CADDY, f"10.9.9.9, {BALANCER}", "10.9.9.9"),
    ],
)
def test_the_address_is_the_one_before_our_proxies(sender, forwarded, client):
    request = through(sender, forwarded)
    assert request.pz_client_ip == client
    assert get_client_ip(request) == client, "Plane reads another address"


def test_https_is_believed_only_from_a_trusted_proxy():
    assert through(CADDY, VISITOR, HTTP_X_FORWARDED_PROTO="https").is_secure()
    assert not through(VISITOR, HTTP_X_FORWARDED_PROTO="https").is_secure()


def test_a_mistake_in_the_setting_stops_the_start():
    with pytest.raises(ValueError, match="10.0.0.0/8,"):
        networks("10.0.0.0/8, 10.1.0.0/16")
