# SPDX-License-Identifier: AGPL-3.0-only

"""What is wrong with what a person typed, with the place it is wrong (FR-19.6).

Each problem has a code, the characters it covers and the values its text needs. The text is
`formulas.problem.<code>` in the person's language, so the editor can underline the place and say what to do.
"""

from dataclasses import dataclass, field

# The longest formula, the most parts and the deepest nesting (design 8.2). Each part of the tree is one node; a
# chain such as `a + b - c` is one node with three parts below it, so summing many fields does not nest deeply.
MAX_LENGTH = 2000
MAX_NODES = 500
MAX_DEPTH = 32

FIELD = "field"
# A date rule of a template (design 11.14): `{{launch}} - 2 weeks`.
TEMPLATE = "template"
DIALECTS = (FIELD, TEMPLATE)


@dataclass(frozen=True)
class Limits:
    length: int
    nodes: int
    depth: int
    # The problem codes, whose texts differ: a formula field is split in two, a template rule is kept short.
    prefix: str = ""

    def code(self, code):
        return self.prefix + code


LIMITS = {FIELD: Limits(MAX_LENGTH, MAX_NODES, MAX_DEPTH), TEMPLATE: Limits(300, 60, 12, "rule_")}


@dataclass(frozen=True)
class Problem:
    code: str
    start: int
    end: int
    params: dict = field(default_factory=dict)

    def message(self, locale):
        from orgdesk.core import i18n

        return i18n.t(f"formulas.problem.{self.code}", locale, **self.params)

    def as_json(self, locale):
        return {"from": self.start, "to": self.end, "code": self.code, "message": self.message(locale)}


class FormulaError(Exception):
    """Stops reading at the first problem that leaves nothing after it to read."""

    def __init__(self, problem):
        super().__init__(problem.code)
        self.problem = problem


def stop(code, start, end, **params):
    raise FormulaError(Problem(code, start, end, params))
