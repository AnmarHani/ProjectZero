# SPDX-License-Identifier: AGPL-3.0-only

"""The order formula fields are calculated in, and loops between them (FR-19.5).

`graph` maps a formula field's ID to the IDs of the fields it reads on the same item (`od_items_formula_dep` rows that
are not `via_children`). A formula that reads a field on its sub-items is not part of a loop, since sub-items are
calculated before their parent.
"""


def loop_through(graph, start):
    """The fields of a loop that runs from `start` back to it, in order, or None. Used before a formula is saved, with
    the new formula's reads in `graph`, so that the person is told which fields form the loop."""
    path = [start]
    seen = {start}
    stack = [iter(sorted(graph.get(start, ())))]
    while stack:
        for next_node in stack[-1]:
            if next_node == start:
                return list(path)
            if next_node not in seen:
                seen.add(next_node)
                path.append(next_node)
                stack.append(iter(sorted(graph.get(next_node, ()))))
                break
        else:
            stack.pop()
            path.pop()
    return None


def in_order(graph):
    """Every formula field in `graph`, each after the formula fields it reads. Fields in a loop come last, in a stable
    order, so that a loop that slipped in stops nothing else from being calculated."""
    waiting = {node: {dep for dep in deps if dep in graph and dep != node} for node, deps in graph.items()}
    order = []
    ready = sorted(node for node, deps in waiting.items() if not deps)
    while ready:
        node = ready.pop(0)
        order.append(node)
        del waiting[node]
        for other, deps in waiting.items():
            if node in deps:
                deps.discard(node)
                if not deps:
                    ready.append(other)
        ready.sort()
    return order + sorted(waiting)
