# SPDX-License-Identifier: AGPL-3.0-only

from django.urls import path

from projectzero.core.autoload import import_all

PZ_PREFIX = "api/pz/"

# Full URL pattern -> what the route gate must know about it. The key is what
# Django reports as `request.resolver_match.route`.
DECLARED = {}


def pz_path(route, view, name, *, returns_data=True, audit=None, ai_assisted=False):
    """A route of ours, relative to /api/pz/. Put it in `pz_urlpatterns` of a module in `<app>/routes/`."""
    _declare(PZ_PREFIX + route, returns_data, audit, ai_assisted)
    return path(route, view, name=name)


def plane_path(route, view, name, *, returns_data=True, audit=None, ai_assisted=False):
    """A Plane address answered by our view instead. Put it in `plane_urlpatterns`."""
    _declare(route, returns_data, audit, ai_assisted)
    return path(route, view, name=name)


def _declare(pattern, returns_data, audit, ai_assisted):
    DECLARED[pattern] = {"returns_data": returns_data, "audit": audit, "ai_assisted": ai_assisted}


def collect(attribute, packages):
    """Join the `attribute` lists of every route module in the given app packages, in name order."""
    patterns = []
    for package in sorted(packages):
        for module in import_all(f"{package}.routes"):
            patterns.extend(getattr(module, attribute, []))
    return patterns
