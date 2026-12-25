# SPDX-License-Identifier: AGPL-3.0-only

"""Reads a formula into a tree of plain JSON, by precedence climbing.

From the loosest to the tightest: comparisons, `&`, `+ -`, `* /`, a sign in front. Operators of one level in a row
become one `chain` node, so `a + b - c` is one node with three parts and adding many fields does not nest. A
comparison takes two sides only: `a < b < c` is refused, since it rarely means what it says.

Every node is a dict with `k` (its kind) and `at` (where it was typed). Nothing in the tree is ever run as code: it
names functions from a fixed table, and the interpreter walks it.
"""

import re
from decimal import Decimal

from projectzero.items.formula import tokens as tk
from projectzero.items.formula.functions import FUNCTIONS
from projectzero.items.formula.problems import FIELD, LIMITS, TEMPLATE, stop

COMPARISONS = ("=", "<>", "<", ">", "<=", ">=")
LEVELS = {**dict.fromkeys(COMPARISONS, 1), "&": 2, "+": 3, "-": 3, "*": 4, "/": 4}
TIGHTEST = 4

# Lengths of time in a template rule, by the word after the number. Two words, as in `3 working days`
# and `3 أيام عمل`, are looked up first.
DURATION_UNITS = {
    **dict.fromkeys(("day", "days", "d", "يوم", "أيام", "ايام", "يوما", "يومًا", "يومان", "يومين"), "days"),
    **dict.fromkeys(
        ("week", "weeks", "w", "أسبوع", "اسبوع", "أسابيع", "اسابيع", "أسبوعا", "أسبوعان", "أسبوعين"), "weeks"
    ),
    **dict.fromkeys(("month", "months", "mo", "شهر", "أشهر", "اشهر", "شهور", "شهرا", "شهران", "شهرين"), "months"),
    **dict.fromkeys(("year", "years", "y", "سنة", "سنه", "سنوات", "عام", "أعوام", "سنتان", "سنتين"), "years"),
    "wd": "working_days",
}
WORKING = {("working", "day"), ("working", "days"), ("يوم", "عمل"), ("أيام", "عمل"), ("ايام", "عمل"), ("يوما", "عمل")}
_ITEM_DATE = r"#([0-9]{1,3})\.(start|due)"
_CYCLE_DATE = r"([a-z][a-z0-9_]{0,63})\.(start|end)"
_VARIABLE = r"[a-z][a-z0-9_]{0,63}"


def parse(source, dialect=FIELD):
    """The tree of `source`, or `FormulaError` with the first problem."""
    tokens = tk.read(source, dialect)
    if tokens[0].kind == tk.END:
        stop("empty", 0, len(source))
    reader = _Reader(tokens, dialect)
    tree = reader.binary(1)
    rest = reader.peek
    if rest.kind == tk.CLOSE:
        stop("unopened_parenthesis", rest.start, rest.end)
    if rest.kind != tk.END:
        stop("unexpected_after", rest.start, rest.end)
    # Operators add tree levels without opening parentheses. Apply the same limit as a stored tree.
    if depth(tree) > reader.limits.depth:
        stop(reader.limits.code("too_deep"), *tree["at"], limit=reader.limits.depth)
    return tree


def depth(node):
    """How deeply the tree nests. A stored tree is checked against the limit as well as a typed one."""
    below = [depth(child) for child in children(node)]
    return 1 + max(below, default=0)


def size(node):
    return 1 + sum(size(child) for child in children(node))


def children(node):
    if node["k"] == "neg":
        return [node["arg"]]
    return node.get("args", [])


class _Reader:
    def __init__(self, tokens, dialect):
        self.tokens = tokens
        self.dialect = dialect
        self.limits = LIMITS[dialect]
        self.position = 0
        self.nesting = 0
        self.nodes = 0

    @property
    def peek(self):
        return self.tokens[self.position]

    def take(self):
        token = self.tokens[self.position]
        self.position += 1
        return token

    def node(self, kind, start, end, **parts):
        self.nodes += 1
        if self.nodes > self.limits.nodes:
            stop(self.limits.code("too_many_parts"), start, end, limit=self.limits.nodes)
        return {"k": kind, "at": [start, end], **parts}

    def enter(self, token):
        self.nesting += 1
        if self.nesting > self.limits.depth:
            stop(self.limits.code("too_deep"), token.start, token.end, limit=self.limits.depth)

    def leave(self):
        self.nesting -= 1

    def binary(self, level):
        if level > TIGHTEST:
            return self.unary()
        first = self.binary(level + 1)
        ops, op_at, args = [], [], [first]
        while self.peek.kind == tk.SIGN and LEVELS.get(self.peek.value) == level:
            sign = self.take()
            if level == 1 and ops:
                stop("chained_comparison", sign.start, sign.end)
            args.append(self.binary(level + 1))
            ops.append(sign.value)
            op_at.append([sign.start, sign.end])
        if not ops:
            return first
        start, end = args[0]["at"][0], args[-1]["at"][1]
        if level == 1:
            return self.node("cmp", start, end, op=ops[0], op_at=op_at[0], args=args)
        return self.node("chain", start, end, ops=ops, op_at=op_at, args=args)

    def unary(self):
        token = self.peek
        if token.kind == tk.SIGN and token.value in ("+", "-"):
            self.take()
            self.enter(token)
            operand = self.unary()
            self.leave()
            if token.value == "+":
                return operand
            return self.node("neg", token.start, operand["at"][1], arg=operand)
        return self.primary()

    def primary(self):
        token = self.take()
        if token.kind == tk.NUMBER:
            if self.dialect == TEMPLATE and self.peek.kind == tk.WORD:
                return self.duration(token)
            return self.node("num", token.start, token.end, v=token.value)
        if token.kind == tk.DATE:
            return self.node("date", token.start, token.end, v=token.value)
        if token.kind == tk.TEMPLATE_REF:
            return self.template_ref(token)
        if token.kind == tk.TEXT:
            return self.node("text", token.start, token.end, v=token.value)
        if token.kind == tk.REF:
            return self.node("ref", token.start, token.end, name=token.value)
        if token.kind == tk.WORD:
            return self.word(token)
        if token.kind == tk.OPEN:
            self.enter(token)
            inner = self.binary(1)
            close = self.take()
            if close.kind != tk.CLOSE:
                stop("unclosed_parenthesis", token.start, token.end)
            self.leave()
            return inner
        if token.kind == tk.CLOSE:
            # Inside parentheses or a call a value is missing before it; outside, nothing opened it.
            stop("expected_value" if self.nesting else "unopened_parenthesis", token.start, token.end)
        if token.kind == tk.END:
            stop("ends_early", token.start, token.end)
        stop("expected_value", token.start, token.end)

    def word(self, token):
        upper = token.value.upper()
        if upper in ("TRUE", "FALSE") and self.peek.kind != tk.OPEN:
            return self.node("bool", token.start, token.end, v=upper == "TRUE")
        if self.dialect == TEMPLATE:
            if upper in ("TODAY", "START") and self.peek.kind != tk.OPEN:
                # Written without brackets in a template: `TODAY - 10`, `START + 5 working days`.
                return self.node(upper.lower(), token.start, token.end)
            if not token.value.isascii():
                stop("rule_name_without_braces", token.start, token.end, name=token.value)
        known = upper in FUNCTIONS and self.dialect in FUNCTIONS[upper].dialects
        if self.peek.kind != tk.OPEN:
            if known:
                stop("call_needs_parentheses", token.start, token.end, name=upper)
            stop("unknown_word", token.start, token.end, word=token.value)
        if not known:
            stop("unknown_function", token.start, token.end, name=token.value)
        self.enter(token)
        self.take()
        args = []
        if self.peek.kind == tk.CLOSE:
            close = self.take()
        else:
            while True:
                args.append(self.binary(1))
                close = self.take()
                if close.kind == tk.CLOSE:
                    break
                if close.kind != tk.COMMA:
                    if close.kind == tk.END:
                        stop("unclosed_call", token.start, token.end, name=upper)
                    stop("expected_comma", close.start, close.end, name=upper)
        self.leave()
        return self.node("call", token.start, close.end, fn=upper, args=args)

    # The template dialect

    def duration(self, number):
        """`10 days`, `3 working days`, `2w`: a whole number and a unit."""
        first = self.take()
        unit, end = None, first.end
        second = self.peek
        if second.kind == tk.WORD and (first.value.lower(), second.value.lower()) in WORKING:
            self.take()
            unit, end = "working_days", second.end
        else:
            unit = DURATION_UNITS.get(first.value.lower())
        if unit is None:
            stop("unknown_length", first.start, first.end, word=first.value)
        if "." in number.value:
            stop("whole_length", number.start, end)
        count = Decimal(number.value)
        return self.node("dur", number.start, end, n=str(int(count)), unit=unit)

    def template_ref(self, token):
        """`{{launch}}`, `{{#3.start}}`, `{{#3.due}}`, `{{cycle1.start}}` or `{{cycle1.end}}`."""
        name = token.value.lower()
        if found := re.fullmatch(_ITEM_DATE, name):
            return self.node("item", token.start, token.end, n=int(found[1]), part=found[2])
        if found := re.fullmatch(_CYCLE_DATE, name):
            return self.node("cycle", token.start, token.end, key=found[1], part=found[2])
        if re.fullmatch(_VARIABLE, name):
            return self.node("var", token.start, token.end, key=name)
        stop("unknown_template_ref", token.start, token.end, name=token.value)
