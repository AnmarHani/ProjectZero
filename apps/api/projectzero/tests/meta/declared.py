# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The tests a file declares, read from its source."""

import ast
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]


def declared_tests(tree):
    """Yield each collected-style test declaration and its qualified name."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            yield node.name, node
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for name, member in declared_tests(node):
                yield f"{node.name}::{name}", member
