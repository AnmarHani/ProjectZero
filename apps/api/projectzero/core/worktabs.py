# SPDX-License-Identifier: AGPL-3.0-only

"""The tabs about requests on "Your work". Each feature registers its own.

    worktabs.register("approvals", lambda user_id: {"count": 2, "sidebar": 2})

`count` is shown on the tab, or nothing if it is None. The `sidebar` numbers of all tabs are shown as one sum beside
"Your work". Without an answer the person has no such tab: it would be empty for good.
"""

ORDER = ("requests", "to-resolve", "approvals", "my_teams")
_tabs = {}


def register(key, fn):
    if key not in ORDER or key in _tabs:
        raise ValueError(f"{key!r} is not one of {ORDER} or is registered already")
    _tabs[key] = fn


def of(user_id):
    found = {key: tab for key in ORDER if key in _tabs and (tab := _tabs[key](user_id))}
    return {
        "tabs": [{"key": key, "count": tab["count"]} for key, tab in found.items()],
        "sidebar_count": sum(tab["sidebar"] for tab in found.values()),
    }
