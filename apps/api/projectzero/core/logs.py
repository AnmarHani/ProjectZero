# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Keeps addresses that are secrets out of the server's log. Whoever reads one there could use it.

Of the page of a form, no line about a request is written at all. It would hold the address, the browser and the ID of
whoever sent an answer, and the second it was sent, also when the form promises that nobody knows them.
"""

import logging
import re

# What writes the addresses of requests. The server of our start scripts is uvicorn, inside gunicorn.
LOGGERS = ("plane.api.request", "django.request", "django.server", "uvicorn.access")
_ANSWERS = "/api/pz/f/"
_SECRET = re.compile(rf"(automation/hooks/|reset-password/|{_ANSWERS}|token=|[?&]code=|[?&]state=)[^&?\s\"']+")


def _masked(value):
    return _SECRET.sub(r"\1…", value) if isinstance(value, str) else value


def _is_access(record):
    return record.name in ("plane.api.request", "uvicorn.access", "django.server")


def mask(record):
    if _is_access(record) and _ANSWERS in record.getMessage():
        return False
    for key, value in list(vars(record).items()):
        if key == "args" and isinstance(value, tuple):
            record.args = tuple(map(_masked, value))
        elif key == "request" and _SECRET.search(getattr(value, "path", "")):
            # A formatter that writes everything it is given would write its address too.
            del record.request
        else:
            setattr(record, key, _masked(value))
    return True


def keep_secrets():
    for name in LOGGERS:
        logging.getLogger(name).addFilter(mask)
