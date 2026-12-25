# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Filters module for handling complex filtering operations

# Import all utilities from base modules
from .filter_backend import ComplexFilterBackend as PlaneFilterBackend  # PROJECTZERO-PATCH(P6)
from .converters import LegacyToRichFiltersConverter
from .filterset import BaseFilterSet, IssueFilterSet
from projectzero.core import hooks  # PROJECTZERO-PATCH(P6)


class ComplexFilterBackend(PlaneFilterBackend):  # PROJECTZERO-PATCH(P6) begin
    """Asks for ours at each request: Plane's views import this before our apps are ready, and its tests run without."""

    def filter_queryset(self, request, queryset, view, filter_data=None):
        backend = hooks.call("filter_backend", default=None) or super()
        return backend.filter_queryset(request, queryset, view, filter_data)  # PROJECTZERO-PATCH(P6) end


# Public API exports
__all__ = ["ComplexFilterBackend", "LegacyToRichFiltersConverter", "BaseFilterSet", "IssueFilterSet"]
