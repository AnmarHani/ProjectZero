# SPDX-License-Identifier: AGPL-3.0-only

"""The body that an address takes: what its serializers check, or what stands in `by_hand`."""

from projectzero.api.reference import bodies, by_hand
from projectzero.org.tokens.outside import HIDDEN


def body_of(key, seen):
    """None for an address that takes no body."""
    body = _form(key) or by_hand.BODIES.get(key) or _checked(seen)
    if not body:
        return None
    if "properties" not in body:
        return _named(body)
    left_out = HIDDEN | by_hand.UNTOLD.get(key, set())
    fields = {**body["properties"], **by_hand.ADDED.get(key, {})}
    body = {**body, "properties": {name: one for name, one in fields.items() if name not in left_out}}
    if needed := [name for name in body.pop("required", ()) if name not in left_out]:
        body["required"] = needed
    return _named(body)


def _form(key):
    found = by_hand.FORMS.get(key)
    return bodies.of_name(found) if isinstance(found, str) else found


def _checked(seen):
    """A view can check a body several times, each time for some of its fields."""
    known, needed = {}, set()
    for name, of_what, many, partial in seen["checked"]:
        if of_what == "body":
            one = bodies.of_name(name, many=many, partial=partial)
            if many:
                return one
            known = one["properties"] | known
            needed |= set(one.get("required", ()))
    if not known:
        return None
    if seen["body"]:
        needed &= set(seen["body"].get("required", ()))
    return {"type": "object", "properties": known} | ({"required": sorted(needed)} if needed else {})


def _named(schema):
    """Fields that a serializer takes as they come, and that mean the same everywhere."""
    if "properties" in schema:
        fields = {name: _named(one) or by_hand.NAMED.get(name, {}) for name, one in schema["properties"].items()}
        schema = {**schema, "properties": fields}
    return schema | {key: _named(schema[key]) for key in ("items", "additionalProperties") if schema.get(key)}
