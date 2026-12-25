# SPDX-License-Identifier: AGPL-3.0-only

"""Programs that call the server with an access token."""

import gzip
import json
from uuid import UUID

from django.test import Client

from projectzero.org.gate.patterns import all_patterns, methods_of
from projectzero.org.tokens import service, v1
from projectzero.org.tokens.areas import AREAS, READ_ONLY

EVERYTHING = {area: "read" if area in READ_ONLY else "write" for area in AREAS}


def token(user, areas=None, places=None, *, name="Reports"):
    """`(token, secret)`. Without `areas` it may do everything that the person may."""
    places = places and [{kind: UUID(str(id)) for kind, id in place.items()} for place in places]
    return service.make(user, name=name, areas=areas or EVERYTHING, places=places, expires_at=None)


def with_secret(secret, client=None):
    """`with_secret(secret)("GET", "projects/")`, below /api/v1/."""
    client = client or Client()

    def call(method, path, body=None, **headers):
        return _unpacked(
            client.generic(
                method,
                path if path.startswith("/") else f"/api/v1/{path}",
                "" if body is None else json.dumps(body),
                "application/json",
                headers={"Authorization": f"Bearer {secret}", "Accept-Encoding": "gzip", **headers},
            )
        )

    return call


def _unpacked(response):
    """Most programs ask for packed answers without knowing it, and unpack them the same way."""
    if response.get("Content-Encoding") == "gzip":
        del response["Content-Encoding"]
        if response.streaming:
            response.streaming_content = [gzip.decompress(b"".join(response.streaming_content))]
        else:
            response.content = gzip.decompress(response.content)
    return response


def program(user, areas=None, places=None, **more):
    return with_secret(token(user, areas, places, **more)[1])


def every_address():
    """`(method, route, address, whether a program asks there)` for all that the server answers: what a browser asks
    for, the same under its name for programs, and what Plane itself has for programs, which nobody reaches."""
    for route, view in all_patterns().items():
        for method in methods_of(view):
            yield method, route, route, route.startswith(v1.PREFIX)
            if row := v1.row_of(route, method):
                yield method, route, f"{v1.PREFIX}{row.public}/", True


def program_client(user):
    """A client for `every_address`, with a token for everything that the person may do."""
    return Client(raise_request_exception=False, headers={"Authorization": f"Bearer {token(user)[1]}"})
