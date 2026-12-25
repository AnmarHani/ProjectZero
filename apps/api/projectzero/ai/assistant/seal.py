# SPDX-License-Identifier: AGPL-3.0-only

"""Signs each proposed action for one person, one plan and half an hour.

A plan is stored nowhere. It is the actions that carry its ID, so one that was stopped halfway can still be confirmed.
"""

from datetime import timedelta

from django.core import signing

from projectzero.core.errors import Conflict, NotFound

SALT = "projectzero.ai.assistant.plan"
LASTS = timedelta(minutes=30)


class NotYours(NotFound):
    """It was changed, or it was signed for somebody else."""


class Expired(Conflict):
    def __init__(self):
        super().__init__("plan_expired", message_key="ai.plan_expired")


def sign(user, plan_id, n, action):
    held = {"user": str(user.id), "plan": str(plan_id), "n": n, "action": action}
    return signing.dumps(held, salt=SALT, compress=True)


def read(user, signed):
    """`(plan_id, n, action)`"""
    try:
        held = signing.loads(signed, salt=SALT)
        if held["user"] != str(user.id):
            raise NotYours()
        signing.loads(signed, salt=SALT, max_age=LASTS)
    except signing.SignatureExpired:
        raise Expired() from None
    except signing.BadSignature:
        raise NotYours() from None
    return held["plan"], held["n"], held["action"]
