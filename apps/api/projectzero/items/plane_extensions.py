# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""P10 and P11 also load in standalone Plane, where Django has no ProjectZero models."""

from django.apps import apps

if apps.is_installed("projectzero.items"):
    from projectzero.items.second_names import WithSecondName as WithSecondName
    from projectzero.items.sticky_pins import WithPin as WithPin
    from projectzero.items.sticky_pins import narrowed as narrow_stickies
else:

    class WithPin:
        pass

    class WithSecondName:
        pass

    def narrow_stickies(stickies, request):
        return stickies
