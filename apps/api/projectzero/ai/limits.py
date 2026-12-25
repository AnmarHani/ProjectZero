# SPDX-License-Identifier: AGPL-3.0-only

"""One run per person, and as many at the same time as the AI server can take. Everybody else waits in line.
It also counts the runs: of each person in an hour, and of the whole organization in 24 hours.

The counts live in Valkey, because several processes share them. A place ends 30 seconds after it was last renewed, so
a process that dies blocks nobody for longer. These functions wait for the network: call them through `sync_to_async`.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import cache
from math import ceil

from asgiref.sync import sync_to_async

from projectzero.ai import config
from projectzero.core.errors import PzError
from plane.settings.redis import redis_instance

SECONDS = 30
RENEW_EVERY = 10
ASK_AGAIN_SECONDS = 2
HOUR = 3600
# The last 24 hours, not a date: it needs no time zone, and there is no rush at midnight.
DAY = 24 * HOUR

RUNNING, LINE, WAITING = "pz:ai:running", "pz:ai:line", "pz:ai:waiting"
ORGANIZATION = "pz:ai:day"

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

# Answers {0}, or the number of the limit that refuses and the time at which it has room again. KEYS are the runs that
# each limit counts. ARGV says whether this is a run that counts, who it is, and for each key its seconds and how many
# runs it allows, where 0 is unlimited. Every limit is asked before one counts, so a refused run counts nowhere.
COUNT = """
local time = redis.call('TIME')
local now = time[1] + time[2] / 1000000
for i, key in ipairs(KEYS) do
  local seconds, allowed = tonumber(ARGV[i * 2 + 1]), tonumber(ARGV[i * 2 + 2])
  redis.call('ZREMRANGEBYSCORE', key, '-inf', now - seconds)
  local over = redis.call('ZCARD', key) - allowed
  if allowed > 0 and over >= 0 then
    return {i, tostring(redis.call('ZRANGE', key, over, over, 'WITHSCORES')[2] + seconds)}
  end
end
if ARGV[1] == '1' then
  for i, key in ipairs(KEYS) do
    redis.call('ZADD', key, now, time[1] .. '.' .. time[2] .. ':' .. ARGV[2])
    redis.call('EXPIRE', key, ARGV[i * 2 + 1])
  end
end
return {0}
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


def _counted(user_id):
    """What counts the runs, for how many seconds, and how many it allows. Also counted while unlimited, so that an
    admin sees the use before setting a limit."""
    settings = config.get()
    return [
        (ORGANIZATION, DAY, settings["organization_daily"]),
        (f"pz:ai:hour:{user_id}", HOUR, settings["per_person_hourly"]),
    ]


def check_hourly(user_id, count=True):
    """Count a run of this person, or only look. Refuses when they had all that an hour allows, or when the
    organization had all that a day allows."""
    counted = _counted(user_id)
    numbers = [number for _, seconds, allowed in counted for number in (seconds, allowed)]
    refused, *until = _valkey().eval(
        COUNT, len(counted), *(key for key, *_ in counted), int(count), str(user_id), *numbers
    )
    if refused:
        until = datetime.fromtimestamp(float(until[0]), UTC)
        minutes = max(ceil((until - datetime.now(UTC)).total_seconds() / 60), 1)
        details = {"until": until.isoformat(timespec="seconds"), "minutes": minutes}
        if refused == 1:
            details["hours"] = ceil(minutes / 60)
            raise PzError("ai_organization_limit_reached", 429, details, message_key="ai.ai_organization_limit_reached")
        raise PzError("ai_limit_reached", 429, details, message_key="ai.ai_limit_reached")


def left_this_hour(user_id):
    """How many runs this person may still start, by both limits. None when both are unlimited."""
    left = [max(allowed - _used(key, seconds), 0) for key, seconds, allowed in _counted(user_id) if allowed]
    return min(left, default=None)


def used_today():
    """The runs of the whole organization in the last 24 hours."""
    return _used(ORGANIZATION, DAY)


def _used(key, seconds):
    now, _ = _valkey().time()
    return _valkey().zcount(key, now - seconds, "+inf")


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
