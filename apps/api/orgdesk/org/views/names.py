# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers


class Name(serializers.Serializer):
    """The name of a `NamedModel`: `{en, ar, label}`. Rows to be shown come from `.labelled(locale)`."""

    en = serializers.CharField(source="name_en", max_length=255, allow_blank=True, default="")
    ar = serializers.CharField(source="name_ar", max_length=255, allow_blank=True, default="")
    label = serializers.CharField(read_only=True)

    def __init__(self, **kwargs):
        super().__init__(source="*", **kwargs)

    def validate(self, names):
        if not any(names.values()):
            raise serializers.ValidationError("Needs a name in one language", code="required")
        return names
