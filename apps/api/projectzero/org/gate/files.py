# SPDX-License-Identifier: AGPL-3.0-only

"""Every address of Plane's that names one file. A file that the caller may not see, because a field limited to some
roles holds it (`items.field_files`) or because it stands in a doc that is closed to them, answers as one that does not
exist, whatever the method: the view is handed the ID of a file that nobody has, so that each address gives its own
answer for that."""

import uuid

from projectzero.core import hooks
from projectzero.org import doc_access
from plane.db.models import FileAsset

FILES = "api/assets/v2/"
RESTORE = "/restore/<uuid:asset_id>/"
NOWHERE = uuid.UUID(int=0)


def check(request, route, kwargs):
    if not route.startswith(FILES):
        return
    # `<uuid:pk>` is a file at every address below FILES that has it, `<uuid:entity_id>` never.
    for name in ("asset_id", "pk"):
        if kwargs.get(name) and _is_closed(request.user, kwargs[name], route):
            kwargs[name] = NOWHERE


def _is_closed(user, file_id, route):
    if hooks.call("is_file_hidden", user, file_id, default=False):
        return True
    file = FileAsset.all_objects.filter(id=file_id).values("page_id", "entity_type").first()
    if file is None:
        return False
    if file["page_id"]:
        links = doc_access.visible_links(user.id).filter(page_id=file["page_id"])
        return not (user.is_authenticated and links.exists())
    # Only a picture in a text comes back, when its deletion is undone.
    return route.endswith(RESTORE) and file["entity_type"] == FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
