# SPDX-License-Identifier: AGPL-3.0-only

"""What happens to requests, for those who have to do something about it.

    @events.on("opened")
    def tell_the_resolvers(request, actor, **data): ...

A handler runs in the transaction of the change: what it writes is saved with it, and its error undoes both. `actor` is
the person who made the change, or None. For an automation it is whoever it shows. A draft can be cancelled too, so look
at `submitted_at` before telling others.
"""

from collections import defaultdict

from projectzero.core import acting

_handlers = defaultdict(list)


def on(name):
    def register(fn):
        _handlers[name].append(fn)
        return fn

    return register


def emit(name, request, actor=None, **data):
    for fn in _handlers[name]:
        fn(request, acting.shown(actor), **data)
