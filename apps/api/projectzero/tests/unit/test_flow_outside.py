# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""Calls to other servers: where they may go, where a secret may go, and what comes back."""

import time
from ipaddress import ip_network

import pytest
import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError

from projectzero.auto.flow import connections, outside, values
from projectzero.auto.flow.outside import address_of, call, secret_of
from projectzero.auto.registry import Bad
from projectzero.tests.net import net  # noqa: F401

pytestmark = [pytest.mark.unit, pytest.mark.feature("automations")]

API, OTHER = "api.example.com", "other.example.com"
WORD = "S3cret/word+1"
SECRET = secret_of([API], {"authorization": f"Bearer {WORD}"}, WORD)


def refused(*args, **more):
    with pytest.raises(Bad) as caught:
        call(*args, **more)
    return caught.value.code


@pytest.mark.parametrize(
    "text, address, host",
    [
        ("https://API.Example.com", "https://api.example.com/", API),
        (" https://api.example.com:443/a?b=1#c ", "https://api.example.com/a?b=1", API),
        ("https://api.example.com.:8443/a", "https://api.example.com:8443/a", f"{API}:8443"),
        ("http://api.example.com:80/", "http://api.example.com/", API),
        ("http://api.example.com:443/", "http://api.example.com:443/", f"{API}:443"),
        ("https://bücher.example/ä", "https://xn--bcher-kva.example/ä", "xn--bcher-kva.example"),
        ("https://[2001:db8::1]/", "https://[2001:db8::1]/", "[2001:db8::1]"),
    ],
)
def test_addresses(text, address, host):
    assert address_of(text) == (address, host)


@pytest.mark.parametrize(
    "text",
    [
        "", "api.example.com", "ftp://api.example.com", "file:///etc/passwd", "https://", "https:///a", "//a.example",
        "https://me:word@api.example.com/", "https://api.example.com\\@evil.example/", "https://api.example.com:x/",
        "https://api.example.com:99999/", "https://a..example.com/", "https://a b.example.com/", "https://[::1",
        "https://a.example%2Eevil%2Eexample/", "javascript:alert(1)", f"https://{'a' * 70}.example.com/",
    ],
)  # fmt: skip
def test_what_is_no_address(text):
    with pytest.raises(Bad) as caught:
        address_of(text)
    assert caught.value.code == "bad_address"


def test_a_call(net):
    net.on(API, (201, {"X-Page": "2", "Set-Cookie": "a=b", "X-Api-Key": "k"}, {"id": 1}))
    answer = call("POST", f"https://{API}/a?b=1", headers={"X-One": "سارة"}, data=b"{}", secret=SECRET)
    assert (answer.status, answer.data) == (201, {"id": 1})
    assert answer.headers == {"content-type": "application/json", "x-page": "2"}
    [made] = net.calls
    assert (made.scheme, made.method, made.path, made.query, made.body) == ("https", "POST", "/a", {"b": "1"}, b"{}")
    assert made.headers["authorization"] == f"Bearer {WORD}" and made.headers["x-one"] == "سارة"
    assert max(made.timeout) <= 30 and made.timeout[0] <= 10


# Where it may go.


def test_nothing_inside_can_be_reached(net, settings):
    net.on("inside.example.com", "PRIVATE", ips=["10.0.0.5"])
    net.on("mixed.example.com", "PRIVATE", ips=["93.184.216.9", "127.0.0.1"])
    inside = "inside.example.com", "mixed.example.com", "127.0.0.1", "169.254.169.254", "[::1]", "0.0.0.0", "10.1.1.1"
    # One that does not exist looks the same.
    for host in (*inside, "nobody.example.com"):
        assert refused("GET", f"https://{host}/") == "cannot_reach", host
    assert not net.calls
    settings.WEBHOOK_ALLOWED_HOSTS = ["Inside.example.com"]
    assert call("GET", "http://inside.example.com/").text == "PRIVATE"
    # What an admin trusts for the addresses that they chose does not hold for one that anybody may choose.
    settings.WEBHOOK_ALLOWED_IPS = [ip_network("10.0.0.0/8")]
    net.calls.clear()
    assert refused("GET", "http://inside.example.com/", trusting=False) == "cannot_reach" and not net.calls


def test_a_redirect_leads_nowhere_inside(net):
    net.on("inside.example.com", "PRIVATE", ips=["10.0.0.5"])
    for target in (
        "https://inside.example.com/",
        "http://127.0.0.1/",
        "file:///etc/passwd",
        "https://[::1",
        "//10.0.0.1",
    ):
        net.on(API, (302, {"Location": target}, ""))
        assert refused("GET", f"https://{API}/", stay=False) == "cannot_reach", target
    assert {made.host for made in net.calls} == {API}


def test_a_circle_of_redirects_ends(net):
    net.on(API, (302, {"Location": "/again"}, ""))
    assert refused("GET", f"https://{API}/") == "cannot_reach" and len(net.calls) == 6


# Where the secret goes.


def test_a_secret_stays_with_its_servers(net):
    net.on(OTHER, "ok")
    assert refused("GET", f"https://{OTHER}/", secret=SECRET) == "wrong_host"
    assert refused("GET", f"https://{API}:8443/", secret=SECRET) == "wrong_host"
    assert refused("GET", f"https://{API}.evil.example/", secret=SECRET) == "wrong_host"
    assert refused("GET", f"http://{API}/", secret=SECRET) == "needs_https"
    assert not net.calls


def test_a_secret_is_not_taken_along_to_another_server(net):
    net.on(OTHER, (302, {"Location": f"https://{API}/back"}, ""))
    net.on(API, (307, {"Location": f"https://{OTHER}/there"}, ""), "ok")
    more = {"X-Own": WORD, "Content-Type": "text/plain"}
    assert call("PUT", f"https://{API}/", headers=more, secret=SECRET, stay=False).text == "ok"
    first, there, back = net.calls
    assert first.headers["authorization"] and first.headers["x-own"]
    assert there.host == OTHER and WORD not in str(there.headers) and there.method == "PUT"
    assert there.headers["content-type"] == "text/plain"
    # Its own server gets it again, and what the step wrote by hand does not come back.
    assert back.headers["authorization"] and "x-own" not in back.headers


@pytest.mark.parametrize("status, method", [(301, "PUT"), (307, "POST"), (308, "POST")])
def test_the_content_is_not_taken_along_to_another_server(net, status, method):
    net.on(OTHER, "ok")
    net.on(API, (status, {"Location": f"https://{OTHER}/there"}, ""))
    assert refused(method, f"https://{API}/", data=b"a", stay=False) == "moved_away"
    assert {made.host for made in net.calls} == {API}
    # As a browser does, the next call is a GET without content.
    net.on(API, (303, {"Location": f"https://{OTHER}/there"}, ""))
    assert call(method, f"https://{API}/", data=b"a", stay=False).text == "ok"
    assert (net.calls[-1].method, net.calls[-1].body) == ("GET", b"")


@pytest.mark.parametrize(
    "name", ["Host", "Forwarded", "X-Forwarded-For", "x-forwarded-proto", "X_Forwarded_Host", "X-Real-IP", "a b"]
)
def test_nobody_chooses_a_header_that_says_who_asks(name):
    assert not connections.is_free(name)
    assert connections.is_free("X-Api-Key") and connections.is_free("X-Forward")


def test_a_secret_is_not_sent_in_the_open_after_a_redirect(net):
    net.on(API, (302, {"Location": f"http://{API}/open"}, ""), "ok")
    assert call("GET", f"https://{API}/", secret=SECRET, stay=False).text == "ok"
    assert net.calls[1].scheme == "http" and WORD not in str(net.calls[1].headers)


def test_some_calls_never_leave_their_server(net):
    net.on(OTHER, "ok")
    net.on(API, (307, {"Location": f"https://{OTHER}/"}, ""))
    assert refused("POST", f"https://{API}/", data=b"client_secret=x") == "wrong_host"
    net.on(API, (307, {"Location": "/moved"}, ""), "ok")
    assert call("POST", f"https://{API}/", data=b"x").text == "ok"
    assert {made.host for made in net.calls} == {API} and net.calls[-1].body == b"x"


@pytest.mark.parametrize(
    "status, method, body", [(301, "GET", b""), (302, "GET", b""), (303, "GET", b""), (308, "POST", b"a")]
)
def test_what_a_redirect_does_to_the_call(net, status, method, body):
    net.on(API, (status, {"Location": "/b"}, ""), "ok")
    call("POST", f"https://{API}/a", headers={"content-type": "text/plain"}, data=b"a")
    assert (net.calls[1].method, net.calls[1].body, net.calls[1].path) == (method, body, "/b")
    assert ("content-type" in net.calls[1].headers) is bool(body)


def test_a_secret_is_taken_out_of_what_comes_back():
    told = {"echo": f"Bearer {WORD}", "list": ["https://x/?k=S3cret%2Fword%2B1", 7], WORD: None}
    assert SECRET.hide(told) == {"echo": "Bearer …", "list": ["https://x/?k=…", 7], "…": None}
    # A secret of one letter would hide every text.
    assert secret_of([API], {}, "a").hide("banana") == "banana"


# What comes back.


def test_how_much_and_how_long(net):
    net.on(API, "a" * outside.LARGEST, "a" * (outside.LARGEST + 1))
    assert len(call("GET", f"https://{API}/").content) == outside.LARGEST
    assert refused("GET", f"https://{API}/") == "answer_too_large"
    net.on(API, requests.ReadTimeout(), requests.exceptions.SSLError(), lambda _: time.sleep(5))
    assert refused("GET", f"https://{API}/") == "too_slow"
    assert refused("GET", f"https://{API}/") == "cannot_reach"
    begun = time.monotonic()
    assert refused("GET", f"https://{API}/", seconds=0.2) == "too_slow" and time.monotonic() - begun < 3


def test_nothing_is_sent_twice(net):
    """Only a server that was never reached is followed by its next address."""
    never = requests.ConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "refused")))
    ips = ["93.184.216.1", "93.184.216.2"]
    net.on(API, never, "ok", ips=ips)
    assert call("POST", f"https://{API}/").text == "ok" and [made.ip for made in net.calls] == ips
    net.calls.clear()
    net.on(API, requests.ConnectionError("Remote end closed connection"), "ok", ips=ips)
    assert refused("POST", f"https://{API}/") == "cannot_reach" and len(net.calls) == 1


@pytest.mark.parametrize(
    "status, body, code, text",
    [
        (401, {"error": {"message": f"Bad key {WORD}"}}, "refused", "401: Bad key …"),
        (403, {"message": "No\nentry"}, "refused", "403: No entry"),
        (429, "", "busy", "429"),
        (500, "<html>Stack trace</html>", "answered_error", "500"),
        (400, {"error": "bad_request", "error_description": "Why"}, "answered_error", "400: Why"),
        (404, "nothing here", "answered_error", "404: nothing here"),
    ],
)
def test_what_an_error_says(net, status, body, code, text):
    net.on(API, (status, {}, body))
    with pytest.raises(outside.Failed) as caught:
        outside.check(call("GET", f"https://{API}/", secret=SECRET), SECRET)
    assert (caught.value.code, caught.value.text) == (code, text)


# Values from outside in JSON and in addresses.

FOUND = {
    ("a",): 'x", "admin": true, "b": "',
    ("n",): 5,
    ("up",): "..",
    ("list",): [1, 2],
    ("host",): "https://a.example",
    ("evil",): ".evil.example",
}


def test_a_value_cannot_become_a_part_of_the_json():
    made = values.render(
        values.template('{"text": "{{ a }}", "all": "n: {{ n }}", "n": "{{ n }}", "l": "{{ list }}"}'), FOUND.get
    )
    assert made == {"text": FOUND["a",], "all": "n: 5", "n": 5, "l": [1, 2]}
    assert values.render(values.template(" {{ list }} "), FOUND.get) == [1, 2]
    for text in ("{", '{"a": {{ n }}}', "{{ n }}, {{ n }}", "text"):
        with pytest.raises(Bad) as caught:
            values.template(text)
        assert caught.value.code == "bad_json"


@pytest.mark.parametrize(
    "text, address",
    [
        (
            "https://a.example/{{ n }}?q={{ a }}",
            "https://a.example/5?q=x%22%2C%20%22admin%22%3A%20true%2C%20%22b%22%3A%20%22",
        ),
        ("https://a.example/{{ up }}/{{ up }}", "https://a.example/%2E%2E/%2E%2E"),
        ("{{ host }}/{{ host }}", "https://a.example/https%3A%2F%2Fa.example"),
        ("{{ host }}", "https://a.example"),
        ("https://{{ n }}.example/{{ evil }}", "https://5.example/.evil.example"),
        ("https://a.example{{ evil }}", "https://a.example%2Eevil%2Eexample"),
        ("{{ host }}{{ evil }}/", "https://a.example%2Eevil%2Eexample/"),
        ("https://a.example/", "https://a.example/"),
        ("{{ nothing }}", ""),
    ],
)
def test_a_value_cannot_lead_the_call_somewhere_else(text, address):
    assert values.address(text, FOUND.get) == address
