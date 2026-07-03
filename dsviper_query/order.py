"""compare_values — the total ordering primitive, shared by order_by and the match DSL.

Total by construction: None sorts LAST (deterministically), so a collection with
missing/optional keys still orders coherently (no broken transitivity). Among present
values, a wrapped Viper value rides the runtime's total order through Python's native
`<` (trans-type total since 1.2.18 — a heterogeneous collection sorts, no decode);
a native value rides native `<`. Returns -1 / 0 / 1.

Unlike the Node twin, there is no `.compare()` branch: Python has no `.compare()` method
— comparison IS the native `<` operator, which dispatches to the value's total order.
"""


def compare_values(a, b):
    a_nil = a is None
    b_nil = b is None
    if a_nil or b_nil:
        return 0 if a_nil and b_nil else (1 if a_nil else -1)
    if a < b:
        return -1
    if a > b:
        return 1
    return 0
