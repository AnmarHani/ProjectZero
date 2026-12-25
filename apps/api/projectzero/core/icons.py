# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers


class Symbol(serializers.Serializer):
    name = serializers.CharField(max_length=50)
    color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$")


class Emoji(serializers.Serializer):
    value = serializers.CharField(max_length=50)


class Icon(serializers.Serializer):
    """Plane's `TLogoProps`, as its picker gives it: a symbol or an emoji."""

    in_use = serializers.ChoiceField(("icon", "emoji"))
    icon = Symbol(required=False)
    emoji = Emoji(required=False)

    def validate(self, icon):
        if icon.keys() != {"in_use", icon["in_use"]}:
            raise serializers.ValidationError("Needs what is in use and nothing else")
        return icon
