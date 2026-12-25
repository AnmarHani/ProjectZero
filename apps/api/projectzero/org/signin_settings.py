# SPDX-License-Identifier: AGPL-3.0-only

"""The ways to sign in: which are on, what they need, and how their last test went. The secret is never shown.

What Plane's own pages read stays in Plane's configuration table, so the sign-in page, the console and our page always
agree. The approved domains and the tests are ours.

A method that is on has passed a test of exactly the settings it has now, unless it was changed in the console.
"""

import json
import os

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from projectzero.core import audit, i18n, secrets
from projectzero.core.errors import Conflict
from projectzero.org.models import Provider
from plane.license.models import InstanceConfiguration
from plane.license.utils.instance_value import get_configuration_value

GOOGLE, PASSWORD = Provider.Name.GOOGLE, Provider.Name.PASSWORD
CLIENT_ID, CLIENT_SECRET = "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"
# Method -> the key that switches it on, and what Plane takes it for when nobody has set it.
SWITCHES = {GOOGLE: ("IS_GOOGLE_ENABLED", "0"), PASSWORD: ("ENABLE_EMAIL_PASSWORD", "1")}

audit.register_action("signin.settings_changed", "signin", keys=("provider", "enabled", "domains", "keys"))


def get(name):
    """The row of a method, with `enabled` as it is now."""
    row = Provider.objects.filter(provider=name).first() or Provider(provider=name)
    row.enabled = _configured(*SWITCHES[name]) == "1"
    return row


def google_client():
    return _configured(CLIENT_ID), _configured(CLIENT_SECRET)


def shown(row, locale):
    answer = {"provider": row.provider, "enabled": row.enabled, "last_test": _last_test(row, locale)}
    fixed = {"enabled": SWITCHES[row.provider][0]}
    if row.provider == GOOGLE:
        client_id, secret = google_client()
        answer |= {"client_id": client_id, "secret_set": bool(secret), "allowed_domains": row.allowed_domains}
        fixed |= {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}
    return answer | {"fixed_by": secrets.fixed_by(**fixed)}


def save(actor, name, values):
    """What is left out stays as it is. Another client ID deletes the stored secret."""
    switch = SWITCHES[name][0]
    keys = {CLIENT_ID: values.get("client_id"), CLIENT_SECRET: values.get("client_secret")}
    if "enabled" in values:
        keys[switch] = "1" if values["enabled"] else "0"
    if any(value is not None for value in keys.values()):
        secrets.refuse_fixed()
    with transaction.atomic():
        # Two people who save at once take turns, also when one of them uses the console.
        list(InstanceConfiguration.objects.select_for_update().values_list("id"))
        before = get(name)
        settings_before = fingerprint(before)
        changed = secrets.write({key: value for key, value in keys.items() if value is not None})
        Provider.objects.update_or_create(
            provider=name,
            defaults={
                "enabled": values.get("enabled", before.enabled),
                "allowed_domains": values.get("allowed_domains", before.allowed_domains),
            },
        )
        after = get(name)

        is_new = not before.enabled or fingerprint(after) != settings_before
        # What the file on the server switches on is on already, tested or not.
        is_fixed = secrets.fixed_by(enabled=switch)
        if after.enabled and is_new and not is_fixed and not _has_passed(after):
            raise Conflict("untested", message_key="signin.untested")
        if before.enabled and not after.enabled and not any(_works(other) for other in SWITCHES if other != name):
            raise Conflict("last_method", message_key="signin.last_method")
        if changed or after.allowed_domains != before.allowed_domains:
            audit.record(
                "signin.settings_changed",
                actor=actor,
                before=_logged(before),
                after=_logged(after) | {"keys": sorted(row.key for row in changed)},
            )


def store_test(name, tested, problem=None):
    """`tested` is the fingerprint of the settings that were tried, `problem` why they did not work."""
    Provider.objects.update_or_create(
        provider=name,
        defaults={
            "last_test_at": timezone.now(),
            "last_test_ok": problem is None,
            "last_test_problem": problem or "",
            "tested_hash": tested,
        },
    )


def fingerprint(row):
    """Another one for other settings, also for another secret. It does not tell what they are."""
    about = [row.provider, sorted(row.allowed_domains), row.settings]
    if row.provider == GOOGLE:
        about += google_client()
    return salted_hmac("projectzero.signin", json.dumps(about, sort_keys=True), algorithm="sha256").hexdigest()


def _configured(key, default=""):
    """As Plane reads it: from the server's environment while the table has no row for it."""
    return get_configuration_value([{"key": key, "default": os.environ.get(key, default)}])[0] or ""


def _has_passed(row):
    return bool(row.last_test_ok) and row.tested_hash == fingerprint(row)


def _works(name):
    return get(name).enabled and (name != GOOGLE or all(google_client()))


def _last_test(row, locale):
    """None when it was about other settings than those of now."""
    if row.tested_hash != fingerprint(row):
        return None
    problem = row.last_test_problem
    return {
        "at": row.last_test_at.isoformat(timespec="seconds"),
        "ok": row.last_test_ok,
        "explanation": i18n.t(f"signin.{problem}", locale) if problem else None,
    }


def _logged(row):
    return {"provider": row.provider, "enabled": row.enabled, "domains": row.allowed_domains}
