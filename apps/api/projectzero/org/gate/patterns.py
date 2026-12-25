# SPDX-License-Identifier: AGPL-3.0-only

from django.urls import URLPattern, get_resolver

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def all_patterns():
    """{route: view} for everything the server answers, with the route as in `request.resolver_match.route`.

    Where two patterns have the same route, Django uses the first, so only that one is listed.
    """
    found = {}
    _walk(get_resolver("projectzero.urls").url_patterns, "", found)
    return found


def methods_of(view):
    """The methods a view answers, without HEAD and OPTIONS."""
    actions = getattr(view, "actions", None)
    if actions:
        return {method.upper() for method in actions} & set(METHODS)
    view_class = class_of(view)
    if view_class is None:
        return {"GET"}
    allowed = getattr(view, "view_initkwargs", {}).get("http_method_names", view_class.http_method_names)
    return {method for method in METHODS if method.lower() in allowed and hasattr(view_class, method.lower())}


def class_of(view):
    return getattr(view, "cls", None) or getattr(view, "view_class", None)


def _walk(patterns, prefix, found):
    for entry in patterns:
        route = prefix + str(entry.pattern).removeprefix("^") if prefix else str(entry.pattern)
        if isinstance(entry, URLPattern):
            found.setdefault(route, entry.callback)
        else:
            _walk(entry.url_patterns, route, found)
