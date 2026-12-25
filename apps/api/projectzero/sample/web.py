# SPDX-License-Identifier: AGPL-3.0-only

"""One person of the sample in front of the web app."""

import json

from django.conf import settings
from rest_framework.test import APIClient


class Failed(Exception):
    """The server refused something that the sample does, so the sample is out of date."""


class Visitor:
    def __init__(self, user, slug, language):
        self.user, self.id, self.slug, self.language = user, str(user.id), slug, language
        self._client = APIClient()
        self._client.force_login(user)

    def _send(self, method, path, body=None):
        answer = getattr(self._client, method)(
            path, body, format="json", HTTP_HOST=_host(), HTTP_ACCEPT_LANGUAGE=self.language
        )
        if answer.status_code >= 300:
            said = answer.content[:600].decode(errors="replace")
            raise Failed(f"{method.upper()} {path} as {self.user.email}: {answer.status_code} {said}")
        return json.loads(answer.content) if answer.content else None

    def ours(self, method, path, body=None):
        return self._send(method, f"/api/pz/{path}", body)

    def plane(self, method, path, body=None):
        return self._send(method, f"/api/workspaces/{self.slug}/{path}", body)


def _host():
    hosts = [host for host in settings.ALLOWED_HOSTS if host != "*"]
    return hosts[0].lstrip(".") if hosts else "localhost"
