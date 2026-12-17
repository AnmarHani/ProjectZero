# SPDX-License-Identifier: AGPL-3.0-only

"""One run per person, and as many at the same time as the AI server can take. Everybody else waits in line.

The counts live in Valkey, because several processes share them. A place ends 30 seconds after it was last renewed, so
a process that dies blocks nobody for longer. These functions wait for the network: call them through `sync_to_async`.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import cache
from math import ceil

from asgiref.sync import sync_to_async

from orgdesk.ai import config
from orgdesk.core.errors import OdError
from plane.settings.redis import redis_instance

SECONDS = 30
RENEW_EVERY = 10
ASK_AGAIN_SECONDS = 2
HOUR = 3600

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

# Answers 0, or the time at which the person may start the next run. ARGV[3] says whether this is one that counts.
COUNT = """
local time = redis.call('TIME')
local now, hour = time[1] + time[2] / 1000000, tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - hour)
local runs = redis.call('ZRANGE', KEYS[1], 0, -1, 'WITHSCORES')
local over = #runs / 2 - tonumber(ARGV[1])
if over >= 0 then return tostring(runs[over * 2 + 2] + hour) end
if ARGV[3] == '1' then
  redis.call('ZADD', KEYS[1], now, time[1] .. '.' .. time[2])
  redis.call('EXPIRE', KEYS[1], hour)
end
return 0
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


def check_hourly(user_id, count=True):
    """Count a run of this person, or only look. Refuses when they had all that an hour allows."""
    allowed = config.get()["per_person_hourly"]
    until = float(_valkey().eval(COUNT, 1, f"od:ai:hour:{user_id}", allowed, HOUR, int(count)))
    if until:
        until = datetime.fromtimestamp(until, UTC)
        minutes = ceil((until - datetime.now(UTC)).total_seconds() / 60)
        details = {"until": until.isoformat(timespec="seconds"), "minutes": max(minutes, 1)}
        raise OdError("ai_limit_reached", 429, details, message_key="ai.ai_limit_reached")


def left_this_hour(user_id):
    """How many runs this person may still start."""
    seconds, _ = _valkey().time()
    started = _valkey().zcount(f"od:ai:hour:{user_id}", seconds - HOUR, "+inf")
    return max(config.get()["per_person_hourly"] - started, 0)


async def wait_for_place(user_id, parallel):
    """Yields the place in line, again and again, until the person may start. Then `held` keeps the place."""
    waiting = True
    try:
        while place := await _in_thread(acquire, user_id, parallel):
            yield place
            await asyncio.sleep(ASK_AGAIN_SECONDS)
        waiting = False
    finally:
        if waiting:
            await asyncio.shield(_in_thread(leave, user_id))


@asynccontextmanager
async def held(user_id):
    """Keeps a place that `acquire` gave, and frees it at the end."""

    async def keep():
        while True:
            await asyncio.sleep(RENEW_EVERY)
            await _in_thread(renew, user_id)

    task = asyncio.create_task(keep())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.shield(_in_thread(release, user_id))


def _in_thread(function, *args):
    return sync_to_async(function, thread_sensitive=False)(*args)
