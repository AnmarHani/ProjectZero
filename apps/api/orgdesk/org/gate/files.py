# SPDX-License-Identifier: AGPL-3.0-only

"""Every address of Plane's that names one file. A file that the caller may not see, because a field limited to some
roles holds it (`items.field_files`), answers as one that does not exist, whatever the method: the view is handed the
ID of a file that nobody has, so that each address gives its own answer for that."""

import uuid

from orgdesk.core import hooks

FILES = "api/assets/v2/"
NOWHERE = uuid.UUID(int=0)


def check(request, route, kwargs):
    if not route.startswith(FILES):
        return
    # `<uuid:pk>` is a file at every address below FILES that has it, `<uuid:entity_id>` never.
    for name in ("asset_id", "pk"):
        if kwargs.get(name) and hooks.call("is_file_hidden", request.user, kwargs[name], default=False):
            kwargs[name] = NOWHERE
