# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Compatibility imports for existing place writers and the one-rule migration."""

from projectzero.org.places import (
    change_kind,
    check_add,
    check_folder,
    create_folder,
    delete_folder,
    move,
    preview,
    put,
    register,
    rename_folder,
    tell_moved_back,
    touch,
)

__all__ = [
    "change_kind",
    "check_add",
    "check_folder",
    "create_folder",
    "delete_folder",
    "move",
    "preview",
    "put",
    "register",
    "rename_folder",
    "tell_moved_back",
    "touch",
]
