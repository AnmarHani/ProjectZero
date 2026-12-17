# SPDX-License-Identifier: AGPL-3.0-only

"""One run per person, and as many at the same time as the AI server can take. Everybody else waits in line.

The counts live in Valkey, because several processes share them. A place ends 30 seconds after it was last renewed, so
a process that dies blocks nobody for longer. These functions wait for the network: call them through `sync_to_async`.
"""

import asyncio
from contextlib import asynccontextmanager
from functools import cache

from asgiref.sync import sync_to_async

from plane.settings.redis import redis_instance

SECONDS = 30
RENEW_EVERY = 10

RUNNING, LINE, WAITING = "od:ai:running", "od:ai:line", "od:ai:waiting"

# Takes a place and answers 0, or answers the person's place in line. RUNNING and WAITING hold the time at which an
# entry ends; LINE holds the time of arrival. A second run of a person who has one running holds nobody up.
TAKE = """
local time = redis.call('TIME')
local now = time[1] + time[2] / 1000000
local person, seconds, parallel = ARGV[1], tonumber(ARGV[2]), tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
for _, gone in ipairs(redis.call('ZRANGEBYSCORE', KEYS[3], '-inf', now)) do
  redis.call('ZREM', KEYS[2], gone)
  redis.call('ZREM', KEYS[3], gone)
end
redis.call('ZADD', KEYS[2], 'NX', now, person)
redis.call('ZADD', KEYS[3], now + seconds, person)
local ahead = 0
for _, other in ipairs(redis.call('ZRANGE', KEYS[2], 0, -1)) do
  if other == person then break end
  if not redis.call('ZSCORE', KEYS[1], other) then ahead = ahead + 1 end
end
local busy = redis.call('ZSCORE', KEYS[1], person)
if busy or redis.call('ZCARD', KEYS[1]) + ahead >= parallel then return ahead + 1 end
redis.call('ZADD', KEYS[1], now + seconds, person)
redis.call('ZREM', KEYS[2], person)
redis.call('ZREM', KEYS[3], person)
return 0
"""

RENEW = """
local time = redis.call('TIME')
redis.call('ZADD', KEYS[1], 'XX', time[1] + time[2] / 1000000 + ARGV[2], ARGV[1])
"""


@cache
def _valkey():
    return redis_instance()


def acquire(user_id, parallel):
    """0 when the person may start now, else their place in line. Ask again every few seconds to keep it."""
    return _valkey().eval(TAKE, 3, RUNNING, LINE, WAITING, str(user_id), SECONDS, parallel)


def leave(user_id):
    """The person stopped waiting."""
    _valkey().zrem(LINE, str(user_id))
    _valkey().zrem(WAITING, str(user_id))


def renew(user_id):
    _valkey().eval(RENEW, 1, RUNNING, str(user_id), SECONDS)


def release(user_id):
    _valkey().zrem(RUNNING, str(user_id))


@asynccontextmanager
async def held(user_id):
    """Keeps a place that `acquire` gave, and frees it at the end."""

    async def keep():
        while True:
            await asyncio.sleep(RENEW_EVERY)
            await sync_to_async(renew, thread_sensitive=False)(user_id)

    task = asyncio.create_task(keep())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.shield(sync_to_async(release, thread_sensitive=False)(user_id))
