# SPDX-License-Identifier: AGPL-3.0-only

"""Questions one app asks another without importing it.

`can_open(user_id, issue_id) -> bool` and `can(user_id, permission, place) -> bool` are answered by
`projectzero.org`. Callers pass `default=False`, so access is refused while nobody answers.

Plane's files ask `projectzero.org.access.plane_filters` and pass what Plane does without us, for Plane's own tests.
"""

_hooks = {}


def register(name, fn):
    if _hooks.get(name, fn) is not fn:
        raise ValueError(f"Hook {name!r} is already registered by {_hooks[name]!r}")
    _hooks[name] = fn


def call(name, *args, default=None):
    fn = _hooks.get(name)
    return default if fn is None else fn(*args)
