# SPDX-License-Identifier: AGPL-3.0-only

import json
from io import BytesIO

from projectzero.core.errors import Invalid


def rewrite(request, strip_keys=(), force_keys=None):
    """Remove and set keys in a JSON body before the view reads it.

    A body that is not a JSON object is refused, because it could carry the keys in a form we do not see.
    """
    if request.content_type not in ("application/json", ""):
        raise Invalid()
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        raise Invalid() from None
    if not isinstance(data, dict):
        raise Invalid()

    data = {key: value for key, value in data.items() if key not in strip_keys} | (force_keys or {})
    raw = json.dumps(data).encode()
    request._body = raw
    request._stream = BytesIO(raw)
    # The view decodes the body with this. In a character set such as UTF-7, our text could turn into other keys.
    request.encoding = "utf-8"
    request.META["CONTENT_LENGTH"] = str(len(raw))
    request.META["CONTENT_TYPE"] = "application/json"
