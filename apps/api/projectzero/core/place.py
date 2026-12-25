# SPDX-License-Identifier: AGPL-3.0-only

import json
from uuid import UUID

from projectzero.core.errors import Invalid
from projectzero.core.permissions import KINDS, ORGANIZATION


def given(value):
    """The place in a body, or written as JSON in an address: `{"organization": true}`, `{"department": <id>}`,
    `{"folder": <id>}`, `{"project": <id>}` or `{"type": <id>}`.

    It may not exist. A view that says whether the caller may decide there before it says whether the place exists
    asks here and not `places.parse`: "not found" for a queue would tell what the ID belongs to.
    """
    try:
        [(place_type, id)] = (json.loads(value) if isinstance(value, str) else value).items()
        if place_type == ORGANIZATION and id is True:
            return {ORGANIZATION: True}
        if place_type in KINDS and place_type != ORGANIZATION:
            return {place_type: UUID(str(id))}
    except (AttributeError, TypeError, ValueError):
        pass
    raise Invalid(details={"fields": {"place": ["invalid"]}})
