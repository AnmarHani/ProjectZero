# SPDX-License-Identifier: AGPL-3.0-only

"""The formula language of formula fields.

A formula is read into a tree (`parser`), checked against the fields the person may use (`check`), and calculated for
each item by walking the tree (`interpreter`). Nothing in a formula is ever run as code or turned into SQL.
`text.to_text` writes a stored tree back with current field names, and `deps` orders formula fields and finds loops
between them.

    checked = check("ROUND({Budget} / 3, 2)", fields)
    if checked.ok:
        result = evaluate(checked.tree, checked.type, Env(today=..., fields={...}))
"""

from projectzero.items.formula.calendar import WeekCalendar
from projectzero.items.formula.check import Checked, FieldInput, FieldTable, Input, check, recheck
from projectzero.items.formula.deps import in_order, loop_through
from projectzero.items.formula.interpreter import Env, Result, evaluate
from projectzero.items.formula.problems import MAX_DEPTH, MAX_LENGTH, MAX_NODES, FormulaError, Problem
from projectzero.items.formula.text import to_text
from projectzero.items.formula.values import Choice

__all__ = [
    "MAX_DEPTH",
    "MAX_LENGTH",
    "MAX_NODES",
    "Checked",
    "Choice",
    "Env",
    "FieldInput",
    "FieldTable",
    "FormulaError",
    "Input",
    "Problem",
    "Result",
    "WeekCalendar",
    "check",
    "evaluate",
    "in_order",
    "loop_through",
    "recheck",
    "to_text",
]
