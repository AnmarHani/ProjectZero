# SPDX-License-Identifier: AGPL-3.0-only

"""What a body or a query holds, read from the serializer that checks it."""

import importlib
import re

from rest_framework import relations, serializers
from rest_framework.fields import empty

from projectzero.api.reference.shapes import types

UUID = {"type": "string", "format": "uuid"}
_SIMPLE = [
    (serializers.UUIDField, UUID),
    (serializers.EmailField, {"type": "string", "format": "email"}),
    (serializers.URLField, {"type": "string", "format": "uri"}),
    (serializers.CharField, {"type": "string"}),
    (serializers.IntegerField, {"type": "integer"}),
    (serializers.FloatField, {"type": "number"}),
    (serializers.DecimalField, {"type": ["number", "string"]}),
    (serializers.BooleanField, {"type": "boolean"}),
    (serializers.DateTimeField, {"type": "string", "format": "date-time"}),
    (serializers.DateField, {"type": "string", "format": "date"}),
    (serializers.TimeField, {"type": "string", "format": "time"}),
    (serializers.FileField, {"type": "string", "format": "binary"}),
    (relations.PrimaryKeyRelatedField, UUID),
]
# The time zones have an address of their own.
_MOST_CHOICES = 60
_LIMITS = {
    "max_length": ("maxLength", "maxItems"),
    "min_length": ("minLength", "minItems"),
    "max_value": ("maximum", "maximum"),
    "min_value": ("minimum", "minimum"),
}


def of_name(name, *, many=False, partial=False):
    """The description for `package.module:Class`, as the tests have written it down."""
    module, _, path = name.partition(":")
    found = importlib.import_module(module)
    for part in path.split("."):
        found = getattr(found, part)
    shape = of_serializer(found(), partial=partial)
    return {"type": "array", "items": shape} if many else shape


def of_serializer(serializer, *, partial=False):
    fields = {
        name: field
        for name, field in serializer.fields.items()
        if not field.read_only and not isinstance(field, serializers.HiddenField)
    }
    shape = {"type": "object", "properties": {name: of_field(field) for name, field in fields.items()}}
    required = [name for name, field in fields.items() if field.required]
    if required and not partial:
        shape["required"] = required
    return shape


def of_field(field):
    shape = dict(_kind(field))
    if shape and field.allow_null and "null" not in types(shape):
        shape["type"] = [*types(shape), "null"]
        if "enum" in shape:
            shape["enum"] = [*shape["enum"], None]
    if field.default is not empty and not callable(field.default) and field.default is not None:
        shape["default"] = field.default
    return shape


def _kind(field):
    if own := getattr(field, "described", None):
        return own
    if isinstance(field, serializers.BaseSerializer) and hasattr(field, "fields"):
        return of_serializer(field)
    if isinstance(field, serializers.MultipleChoiceField):
        return {"type": "array", "items": _choices(field)}
    if isinstance(field, serializers.ChoiceField):
        return _choices(field)
    if isinstance(field, serializers.DictField):
        return {"type": "object", "additionalProperties": of_field(field.child)}
    if isinstance(field, (serializers.ListField, serializers.ListSerializer)):
        return {"type": "array", "items": of_field(field.child), **_limits(field, 1)}
    if isinstance(field, relations.ManyRelatedField):
        return {"type": "array", "items": of_field(field.child_relation)}
    for kind, shape in _SIMPLE:
        if isinstance(field, kind):
            return {**shape, **_limits(field, 0), **_pattern(field)}
    return {}


def _choices(field):
    values = list(field.choices)
    if len(values) > _MOST_CHOICES:
        return {"type": "string"}
    kinds = sorted({"integer" if isinstance(value, int) else "string" for value in values}) or ["string"]
    return {"type": kinds[0] if len(kinds) == 1 else kinds, "enum": values}


def _limits(field, which):
    return {
        names[which]: value
        for name, names in _LIMITS.items()
        if isinstance(value := getattr(field, name, None), (int, float))
    }


def _pattern(field):
    if isinstance(field, serializers.RegexField):
        for check in field.validators:
            if isinstance(found := getattr(check, "regex", None), re.Pattern):
                return {"pattern": found.pattern}
    return {}
