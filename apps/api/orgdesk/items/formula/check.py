# SPDX-License-Identifier: AGPL-3.0-only

"""Gives every part of a formula its type, finds the fields it reads, and says what is wrong (FR-19.6, FR-19.7).

`check(source, fields)` reads what a person typed; `recheck(tree, fields)` checks a stored tree again, for example
after a field it reads changed. Both answer a `Checked`: the tree with `t` (its type) on every node and every
reference turned into the ID of a field or the key of a built-in, the type of the result, the problems, and what the
formula reads, so that its dependencies can be saved (design 8.2).

`fields` says which custom fields the person may use here: `by_name(name)` gives every field with that name, in either
language, and `by_id(id)` one field. A field the person may not see is not in it, so a formula can neither read nor
reveal a restricted field (FR-08.3). Built-ins are found here, by their names in both languages or by `#key`.

A date rule of a template (`dialect="template"`, design 11.14) names no fields. `names` says what it may name instead:
the template's variables, the numbers of its work items and the keys of its cycles. A rule gives a date.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from functools import cache

from orgdesk.items.formula import kinds
from orgdesk.items.formula.functions import FUNCTIONS
from orgdesk.items.formula.parser import depth, parse, size
from orgdesk.items.formula.problems import FIELD, LIMITS, TEMPLATE, FormulaError, Problem
from orgdesk.items.formula.values import fold


@dataclass(frozen=True)
class FieldInput:
    """A custom field as a formula sees it. `type` is None for a field a formula may not read."""

    id: str
    name: str
    type: kinds.Type | None
    names: tuple = ()


class FieldTable:
    """The fields a formula may name, looked up by any of their names without regard to case."""

    def __init__(self, inputs=()):
        inputs = list(inputs)
        self._by_id = {str(one.id): one for one in inputs}
        self._by_name = {}
        for one in inputs:
            for name in {fold(name) for name in (one.name, *one.names) if name}:
                self._by_name.setdefault(name, []).append(one)

    def by_name(self, name):
        return self._by_name.get(fold(name), [])

    def by_id(self, id):
        return self._by_id.get(str(id))


@dataclass(frozen=True)
class Variable:
    """A variable of a template, as a rule sees it. `type` is None for a variable a rule may not read, such as a
    person or a choice."""

    key: str
    label: str
    type: kinds.Type | None


class TemplateNames:
    """What a template rule may name: its variables by key, its work items by number and its cycles by key."""

    def __init__(self, variables=(), items=(), cycles=()):
        self.variables = {one.key: one for one in variables}
        self.items = frozenset(int(n) for n in items)
        self.cycles = frozenset(cycles)


@dataclass(frozen=True)
class Input:
    """Something a formula reads: `field` with its ID or `builtin` with its key, on the item or on its sub-items. A
    template rule reads `var` with its key, `item` as `3.start` or `3.due`, and `cycle` as `cycle1.end`."""

    kind: str
    id: str
    via_children: bool = False


@dataclass
class Checked:
    tree: dict | None
    type: kinds.Type | None
    problems: list = field(default_factory=list)
    inputs: list = field(default_factory=list)
    uses_today: bool = False
    uses_children: bool = False

    @property
    def ok(self):
        return not self.problems


def check(source, fields=None, *, own_id=None, dialect=FIELD, names=None):
    """`own_id` is the formula's own field, which it may not read except on its sub-items."""
    try:
        tree = parse(source, dialect)
    except FormulaError as error:
        return Checked(None, None, [error.problem])
    return _Checker(fields, own_id, dialect, names).run(tree)


def recheck(tree, fields=None, *, own_id=None, dialect=FIELD, names=None):
    limits = LIMITS[dialect]
    if size(tree) > limits.nodes:
        return Checked(None, None, [Problem(limits.code("too_many_parts"), *tree["at"], {"limit": limits.nodes})])
    if depth(tree) > limits.depth:
        return Checked(None, None, [Problem(limits.code("too_deep"), *tree["at"], {"limit": limits.depth})])
    return _Checker(fields, own_id, dialect, names).run(tree)


@cache
def builtin_names():
    """Every name a built-in is known by, in both languages, folded, with its key."""
    from orgdesk.core.i18n import LOCALES, catalogue

    return {fold(catalogue(locale, "formulas")[f"input.{key}"]): key for locale in LOCALES for key in kinds.BUILTINS}


class _Checker:
    def __init__(self, fields, own_id, dialect=FIELD, names=None):
        self.fields = fields if fields is not None else FieldTable()
        self.own_id = str(own_id) if own_id else None
        self.dialect = dialect
        self.names = names if names is not None else TemplateNames()
        self.problems = []
        self.inputs = {}
        self.uses_today = False
        self.uses_children = False

    def run(self, tree):
        typed, type_ = self.visit(tree, via_children=False)
        if type_ is not None and self.dialect == TEMPLATE and type_.kind != kinds.DATE:
            self.problem("duration_place" if type_.kind == kinds.DURATION else "rule_needs_date", tree)
        elif type_ is not None and type_.kind == kinds.DURATION:
            self.problem("duration_place", tree)
        if self.problems:
            return Checked(typed, None, self.problems, list(self.inputs))
        # A formula gives the name of an option as text, since only a dropdown field's own options can be stored.
        result = kinds.T_TEXT if type_.kind == kinds.OPTION else type_
        return Checked(typed, result, [], list(self.inputs), self.uses_today, self.uses_children)

    # Problems, and the helpers the table of functions uses

    def problem(self, code, node, **params):
        return self.problem_at(code, *node["at"], **params)

    def problem_at(self, code, start, end, **params):
        self.problems.append(Problem(code, start, end, params))
        return None

    def need(self, node, type_, kind, code):
        if type_ is None:
            return False
        if type_.kind != kind:
            self.problem(code, node)
            return False
        return True

    def need_amount(self, node, type_, code="needs_amount"):
        if type_ is None:
            return False
        if not type_.is_amount:
            self.problem(code, node)
            return False
        return True

    def need_day(self, node, type_):
        if type_ is None:
            return False
        if not type_.is_day:
            self.problem("needs_date", node)
            return False
        return True

    def join_amounts(self, node, types, start=None, end=None):
        """Numbers and amounts together: an amount in their one currency, or a number. A plain number joins an amount
        as an amount in its currency, so that `{Budget} + 100` and `IF(x, {Budget}, 0)` are amounts."""
        currencies = sorted({t.currency for t in types if t.kind == kinds.MONEY})
        if len(currencies) > 1:
            span = (start, end) if start is not None else node["at"]
            return self.problem_at("mixed_currencies", *span, first=currencies[0], second=currencies[1])
        return kinds.money(currencies[0]) if currencies else kinds.T_NUMBER

    def literal(self, node, table, code):
        """The meaning of a fixed word written in quotes, such as the unit of `DATEADD`."""
        if node["k"] != "text" or fold(node["v"]) not in table:
            return self.problem(code, node)
        return table[fold(node["v"])]

    # The tree

    def visit(self, node, via_children):
        kind = node["k"]
        if kind in ("ref", "field", "builtin"):
            typed, type_ = self.reference(node, via_children)
        elif kind in ("num", "text", "bool", "date", "dur", "today", "start"):
            typed, type_ = self.constant(node)
        elif kind in ("var", "item", "cycle"):
            typed, type_ = self.template_name(node)
        elif kind == "neg":
            arg, arg_type = self.visit(node["arg"], via_children)
            typed = {**node, "arg": arg}
            type_ = arg_type if self.not_a_length(node["arg"], arg_type) and self.need_amount(arg, arg_type) else None
        else:
            reads_children = kind == "call" and FUNCTIONS[node["fn"]].reads_children
            pairs = [self.visit(arg, via_children or reads_children) for arg in node["args"]]
            typed = {**node, "args": [typed_arg for typed_arg, _ in pairs]}
            types = [arg_type for _, arg_type in pairs]
            if kind != "chain" and not all([self.not_a_length(arg, t) for arg, t in zip(node["args"], types)]):
                type_ = None
            else:
                type_ = {"chain": self.chain, "cmp": self.compare, "call": self.call}[kind](typed, types)
        if type_ is not None:
            typed["t"] = str(type_)
        return typed, type_

    def constant(self, node):
        if node["k"] == "today":
            self.uses_today = True
        types = {"num": kinds.T_NUMBER, "text": kinds.T_TEXT, "bool": kinds.T_CHECKBOX, "dur": kinds.T_DURATION}
        return dict(node), types.get(node["k"], kinds.T_DATE)

    def not_a_length(self, node, type_):
        """A length of time stands only after `+` or `-`, to move a date: `{{launch}} - 2 weeks`."""
        if type_ is not None and type_.kind == kinds.DURATION:
            self.problem("duration_place", node)
            return False
        return True

    def template_name(self, node):
        """A variable, a work item's date or a cycle's date that a template rule names."""
        kind = node["k"]
        if kind == "var":
            one = self.names.variables.get(node["key"])
            if one is None:
                return dict(node), self.problem("unknown_variable", node, name=node["key"])
            if one.type is None:
                return dict(node), self.problem("rule_not_readable", node, name=one.label)
            key, type_ = node["key"], one.type
        elif kind == "item":
            if node["n"] not in self.names.items:
                return dict(node), self.problem("unknown_item", node, n=node["n"])
            key, type_ = f"{node['n']}.{node['part']}", kinds.T_DATE
        else:
            if node["key"] not in self.names.cycles:
                return dict(node), self.problem("unknown_cycle", node, name=node["key"])
            key, type_ = f"{node['key']}.{node['part']}", kinds.T_DATE
        self.inputs.setdefault(Input(kind, key), True)
        return dict(node), type_

    def reference(self, node, via_children):
        found = self.resolve(node)
        if found is None:
            return dict(node), None
        source, key, type_, name = found
        if type_ is None:
            self.problem("not_readable", node, name=name)
            return dict(node), None
        if source == "field" and key == self.own_id and not via_children:
            self.problem("refers_to_itself", node)
            return dict(node), None
        self.inputs.setdefault(Input(source, key, via_children), True)
        return {"k": source, "id": key, "at": node["at"]}, type_

    def resolve(self, node):
        """`(source, key, type, name)` of what a reference names, or None after saying why. `{#key}` names a built-in
        or a field by its key, which is how a stored formula keeps reading a field after it is renamed."""
        if node["k"] == "builtin":
            return "builtin", node["id"], kinds.BUILTINS[node["id"]].type, node["id"]
        if node["k"] == "field":
            one = self.fields.by_id(node["id"])
            if one is None:
                return self.problem("field_gone", node)
            return "field", str(one.id), one.type, one.name
        name = node["name"]
        if name.startswith("#"):
            key = name[1:].strip()
            if key in kinds.BUILTINS:
                return "builtin", key, kinds.BUILTINS[key].type, key
            one = self.fields.by_id(key)
            if one is not None:
                return "field", str(one.id), one.type, one.name
        named = self.fields.by_name(name)
        builtin = builtin_names().get(fold(name))
        if len(named) + (builtin is not None) > 1:
            return self.problem("ambiguous_name", node, name=name)
        if builtin is not None:
            return "builtin", builtin, kinds.BUILTINS[builtin].type, name
        if not named:
            return self.problem("unknown_field", node, name=name)
        return "field", str(named[0].id), named[0].type, named[0].name

    def chain(self, node, types):
        if any(t is None for t in types):
            return None
        if node["ops"][0] == "&":
            ok = all([self.not_a_length(arg, t) for arg, t in zip(node["args"], types)])
            return kinds.T_TEXT if ok else None
        result = types[0]
        for op, op_at, left, right, right_type in zip(
            node["ops"], node["op_at"], node["args"], node["args"][1:], types[1:]
        ):
            result = self.arithmetic(op, result, right_type, left, right, op_at)
            if result is None:
                return None
        return result

    def arithmetic(self, op, left_type, right_type, left, right, op_at):
        start, end = op_at[0], right["at"][1]
        if not self.not_a_length(left, left_type):
            return None
        if right_type.kind == kinds.DURATION:
            if op in "+-" and left_type.is_day:
                return left_type
            return self.problem("duration_place", right)
        if self.dialect == TEMPLATE and op in "+-" and (left_type.is_day or right_type.is_day):
            return self.days(op, left_type, right_type, left, right)
        if left_type.is_day or right_type.is_day:
            if left_type.is_day and right_type.is_day and op == "-":
                return self.problem_at("date_minus_date", left["at"][0], end)
            if op in "+-" and (left_type.is_amount or right_type.is_amount):
                return self.problem_at("date_plus_number", left["at"][0], end)
        if op == "+" and kinds.TEXT in (left_type.kind, right_type.kind):
            return self.problem_at("plus_with_text", start, end)
        if not left_type.is_amount:
            return self.problem("needs_amount", left)
        if not right_type.is_amount:
            return self.problem("needs_amount", right)
        if op in "+-":
            return self.join_amounts(None, [left_type, right_type], start, end)
        moneys = [t for t in (left_type, right_type) if t.kind == kinds.MONEY]
        if op == "*":
            if len(moneys) == 2:
                return self.problem_at("money_times_money", start, end)
            return moneys[0] if moneys else kinds.T_NUMBER
        if right_type.kind == kinds.MONEY and left_type.kind == kinds.NUMBER:
            return self.problem_at("number_by_money", start, end)
        if len(moneys) == 2:
            joined = self.join_amounts(None, moneys, start, end)
            return None if joined is None else kinds.T_NUMBER
        return left_type

    def days(self, op, left_type, right_type, left, right):
        """`date + 5` and `date - 5` in a template rule move by whole days. The date comes first."""
        if left_type.is_day and right_type.is_day:
            return self.problem_at("rule_date_minus_date", left["at"][0], right["at"][1])
        if right_type.is_day:
            return self.problem_at("date_first", left["at"][0], right["at"][1])
        if right_type.kind != kinds.NUMBER:
            return self.problem("needs_number", right)
        number = _written_number(right)
        if number is not None and number != number.to_integral_value():
            return self.problem("whole_days", right)
        return left_type

    def compare(self, node, types):
        left, right = types
        if left is None or right is None:
            return None
        op = node["op"]
        if left.is_amount and right.is_amount:
            return None if self.join_amounts(node, types) is None else kinds.T_CHECKBOX
        if left.is_day and right.is_day:
            return kinds.T_CHECKBOX
        pair = {left.kind, right.kind}
        if pair == {kinds.TEXT}:
            return kinds.T_CHECKBOX
        if kinds.OPTION in pair and pair <= {kinds.OPTION, kinds.TEXT}:
            if op not in ("=", "<>"):
                return self.problem_at("cannot_order_options", *node["op_at"])
            return kinds.T_CHECKBOX
        if pair == {kinds.CHECKBOX}:
            if op not in ("=", "<>"):
                return self.problem_at("cannot_order_checkboxes", *node["op_at"])
            return kinds.T_CHECKBOX
        return self.problem("cannot_compare", node)

    def call(self, node, types):
        spec = FUNCTIONS[node["fn"]]
        code = spec.arity_problem(len(types))
        if code:
            return self.problem(code, node, name=node["fn"])
        if node["fn"] == "TODAY":
            self.uses_today = True
        if spec.reads_children:
            self.uses_children = True
        return spec.check(self, node, types)


def _written_number(node):
    """The number written in a rule, as in `TODAY + 1.5` or `TODAY - -2`, or None when it is read from somewhere."""
    if node["k"] == "neg":
        inner = _written_number(node["arg"])
        return None if inner is None else -inner
    return Decimal(node["v"]) if node["k"] == "num" else None
