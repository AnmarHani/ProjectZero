# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Short-lived aggregate results, after dashboard access has been checked on the current request."""

import json
import logging
from datetime import datetime
from hashlib import sha256

from django.core.cache import cache
from django.utils import timezone
from redis.exceptions import RedisError

from projectzero.core import by_token, i18n
from projectzero.ins import cards, lens

logger = logging.getLogger(__name__)
TTL = 30
KINDS = frozenset({"number", "progress", "pie", "bar", "line", "table"})
SOURCES = frozenset({"work_items", "requests"})


def _key(viewer, board, card, filters, month, choice):
    # Include the whole spec, including its filters. Changing a ready-made card need not change its database version.
    parts = [card.kind, card.spec, board.filters, filters, month, i18n.locale_of(viewer), repr(choice)]
    try:
        data = json.dumps(parts, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        return None
    return f"pz:card:v2:{viewer.pk}:{board.pk}:{card.pk}:{card.version}:{sha256(data.encode()).hexdigest()}"


def _remaining(result):
    # Charge query time to the lifetime. Never extend the lifetime when serving a hit.
    age = (timezone.now() - datetime.fromisoformat(result["computed_at"])).total_seconds()
    return TTL - age if 0 <= age < TTL else 0


def saved(viewer, board, card, filters, *, month=None, refresh=False, choice=lens.NOTHING):
    """Cache only saved summary widgets. Detail rows, exports, previews and all other sources stay live."""
    key = None
    # An access token may leave a part out, so what it is shown is not for the person, nor the other way round.
    if by_token.current() is None and card.kind in KINDS and card.spec.get("source") in SOURCES:
        key = _key(viewer, board, card, filters, month, choice)
    if key and not refresh:
        try:
            hit = cache.get(key)
            if hit is not None and _remaining(hit):
                return hit
        except (RedisError, OSError):
            logger.warning("Widget cache unavailable on read")
    result = cards.compute(card.kind, card.spec, viewer.pk, board.filters, filters, month=month, choice=choice)
    if key:
        try:
            if not result.get("error") and (remaining := _remaining(result)):
                cache.set(key, result, timeout=remaining)
            else:
                cache.delete(key)
        except (RedisError, OSError):
            logger.warning("Widget cache unavailable on write")
    return result
