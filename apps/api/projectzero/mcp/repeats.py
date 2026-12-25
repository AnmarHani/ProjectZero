# SPDX-License-Identifier: AGPL-3.0-only

"""The very same call twice within a few minutes is one: an agent that got no answer calls again, and nobody wants two
work items from that. Only what the first call made is remembered, by its reference, and never what it answered."""

import hashlib
import json
import logging

from django.core.cache import cache
from redis.exceptions import RedisError

logger = logging.getLogger("projectzero.mcp")

MINUTES = 10
_RUNNING, _LONGEST_RUN = "", 120  # seconds


class Call:
    def __init__(self, token_id, tool, given):
        text = json.dumps([tool, given], sort_keys=True)
        self._key = f"pz:agent_call:{token_id}:{hashlib.sha256(text.encode()).hexdigest()}"

    def begin(self, *, again):
        """None for a call that has to be done, or the reference that the first one made, which is empty while that one
        still runs."""
        is_new = _kept(cache.set if again else cache.add, self._key, _RUNNING, timeout=_LONGEST_RUN)
        return _kept(cache.get, self._key) if is_new is False else None

    def end(self, ref):
        """`ref` is None when nothing was made, and then the same call may come again."""
        if ref is None:
            _kept(cache.delete, self._key)
        else:
            _kept(cache.set, self._key, ref, timeout=MINUTES * 60)


def _kept(do, *given, **more):
    """None when the cache does not answer. That is no reason to do nothing."""
    try:
        return do(*given, **more)
    except (RedisError, OSError):
        logger.warning("A call of an agent could not be remembered")
        return None
