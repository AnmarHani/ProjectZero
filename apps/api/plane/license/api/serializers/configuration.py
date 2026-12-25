# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from .base import BaseSerializer
from projectzero.core import secrets  # PROJECTZERO-PATCH(P4)
from plane.license.models import InstanceConfiguration


class InstanceConfigurationSerializer(BaseSerializer):
    class Meta:
        model = InstanceConfiguration
        fields = "__all__"

    def to_representation(self, instance):
        data = super().to_representation(instance)
        secrets.represent(instance, data)  # PROJECTZERO-PATCH(P4)

        return data
