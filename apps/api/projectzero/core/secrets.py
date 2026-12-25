# SPDX-License-Identifier: AGPL-3.0-only

"""Passwords and keys in Plane's configuration table. They are written and used by the server, never shown again.

    secrets.set_values(user, {"EMAIL_HOST": "mail.example.com"}, action="email.settings_changed")
    secrets.is_set("EMAIL_HOST_PASSWORD")   # False: the stored password belonged to the old server

Plane's console calls `represent` and `apply` (patches P4 and P5).
"""

from django.conf import settings
from django.db import transaction

from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.utils.cache import invalidate_cache_directly
from plane.utils.instance_config_variables import instance_config_variables
from projectzero.core.errors import Conflict

# Secret -> the keys that say whom it is for. When one of them changes, the stored secret is deleted, so that it is
# never sent to somebody else. A new secret that Plane does not know needs a line here to be stored encrypted.
DEPENDENT = {
    "EMAIL_HOST_PASSWORD": ["EMAIL_HOST", "EMAIL_PORT", "EMAIL_USE_TLS", "EMAIL_USE_SSL"],
    "LLM_API_KEY": ["LLM_BASE_URL"],
    "SPEECH_API_KEY": ["SPEECH_BASE_URL"],
    "GOOGLE_CLIENT_SECRET": ["GOOGLE_CLIENT_ID"],
    "CALENDLY_TOKEN": ["CALENDLY_ORGANIZATION"],
    "MICROSOFT_CLIENT_SECRET": ["MICROSOFT_CLIENT_ID", "MICROSOFT_TENANT"],
}
PLANES = {item["key"]: item for item in instance_config_variables}


def represent(configuration, data):
    """Take the value of a secret out of `data`, the row as Plane shows it, and say only whether one is stored."""
    if configuration.is_encrypted:
        data["value"] = ""
        data["is_set"] = bool(configuration.value)


def apply(configurations, incoming):
    """Put the `incoming` values into the rows and return the rows to store.

    These are the rows given and the secrets to delete, which the caller may not have named. Nothing is saved here.
    """
    rows = {row.key: row for row in configurations}
    changed = set()
    for key, row in rows.items():
        if key not in incoming:
            continue
        value = "" if incoming[key] is None else str(incoming[key]).strip()
        if row.is_encrypted:
            if not value:
                continue
            value = encrypt_data(value)
        if value != (row.value or ""):
            row.value = value
            changed.add(key)

    orphaned = [secret for secret, keys in DEPENDENT.items() if secret not in changed and changed.intersection(keys)]
    for row in InstanceConfiguration.objects.filter(key__in=orphaned):
        if row.value:
            # The row stays. Without it Plane takes the password from the server's environment.
            row.value = ""
            rows[row.key] = row
    return list(rows.values())


def set_values(actor, values, *, action):
    """Write configuration keys and log what changed.

    The entry holds the names of the changed keys as "keys", and the values before and after of those that are not
    secret. Register `action` with "keys" and with each key whose value the log may show.
    """
    from projectzero.core import audit  # Plane's own tests load this module without our apps, so without our tables

    with transaction.atomic():
        changed = write(values)
        if not changed:
            return
        shown = [row for row in changed if not row.is_encrypted]
        audit.record(
            action,
            actor=actor,
            before={row.key: row.value_before for row in shown},
            after={"keys": sorted(row.key for row in changed), **{row.key: row.value for row in shown}},
        )


def write(values):
    """The same for a caller that keeps its own log. Follows the rules of `apply`, and creates keys that do not exist.
    Returns the rows that changed, with the old value of each as `value_before`."""
    with transaction.atomic():
        for key in values:
            planes = PLANES.get(key, {})
            InstanceConfiguration.objects.get_or_create(
                key=key,
                defaults={
                    "category": planes.get("category", ""),
                    "is_encrypted": key in DEPENDENT or planes.get("is_encrypted", False),
                },
            )
        rows = InstanceConfiguration.objects.select_for_update()
        before = {row.key: row.value for row in rows}
        changed = [row for row in apply(rows.filter(key__in=values), values) if row.value != before[row.key]]
        for row in changed:
            row.value_before = before[row.key]
        if changed:
            InstanceConfiguration.objects.bulk_update(changed, ["value"])
            transaction.on_commit(_clear_planes_cache)
        return changed


def _clear_planes_cache():
    for path in ("/api/instances/configurations/", "/api/instances/"):
        invalidate_cache_directly(path=path, user=False)


def fixed_by(**fields):
    """`{field: variable}` of the settings that the file on the server decides, so that a page can lock them.

    Usually there are none: the variables fill the table when the server starts for the first time, and from then on the
    page decides. With `SKIP_ENV_VAR=0` Plane reads its settings from the variables alone and never from the table."""
    return {} if settings.SKIP_ENV_VAR else fields


def refuse_fixed():
    if not settings.SKIP_ENV_VAR:
        raise Conflict("fixed_by_file")


def get_value(key):
    """The value in clear, for use on the server. A secret that can no longer be decrypted is "", but `is_set`."""
    row = InstanceConfiguration.objects.filter(key=key).first()
    if row is None or not row.value:
        return ""
    return decrypt_data(row.value) if row.is_encrypted else row.value


def is_set(key):
    return InstanceConfiguration.objects.filter(key=key).exclude(value=None).exclude(value="").exists()
