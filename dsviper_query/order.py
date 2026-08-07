"""compare_values — the total ordering primitive, shared by order_by and the match DSL.

Total by construction: None sorts LAST (deterministically), so a collection with
missing/optional keys still orders coherently (no broken transitivity). Among present
values, a wrapped Viper value rides the runtime's total order through Python's native
`<` (trans-type total since 1.2.18 — a heterogeneous collection sorts, no decode);
a native value rides native `<`. Returns -1 / 0 / 1.

Unlike the Node twin, there is no `.compare()` branch: Python has no `.compare()` method
— comparison IS the native `<` operator, which dispatches to the value's total order.

Two natives of unrelated kinds (a str and an int) are NOT ordered by `<` — Python raises
where JavaScript coerces. `compare_values` still answers, falling back to a kind order so
a sort can never fail; `ordered` answers None instead, which is what the `$gt/$lt` family
needs: a filter must exclude such a document, not invent a position for it.
"""

# The kinds that can be meaningfully ordered or compared against each other. `bool` is
# kept apart from the numbers on purpose: Python makes True == 1, which is a property of
# the language and not of the typed value model this layer serves.
_KINDS = ((bool, "bool"), (str, "string"), (bytes, "bytes"), (bytearray, "bytes"),
          (int, "number"), (float, "number"), (list, "sequence"), (tuple, "sequence"),
          (dict, "mapping"))


def kind_of(value):
    """The comparison kind of a value. Anything this layer does not recognise natively is
    'viper' — a wrapped value, whose own relations are authoritative and trans-type."""
    for python_type, name in _KINDS:
        if isinstance(value, python_type):
            return name
    return "viper"


def compare_values(a, b):
    a_nil = a is None
    b_nil = b is None
    if a_nil or b_nil:
        return 0 if a_nil and b_nil else (1 if a_nil else -1)
    try:
        if a < b:
            return -1
        if a > b:
            return 1
        return 0
    except TypeError:
        # Unorderable natives: fall back to a stable order over the kinds, so a sort
        # stays total and deterministic rather than raising halfway through.
        ka, kb = kind_of(a), kind_of(b)
        return -1 if ka < kb else (1 if ka > kb else 0)


def ordered(a, b):
    """The comparison the order OPERATORS use: -1 / 0 / 1, or None when the two values
    are not meaningfully ordered (unrelated kinds). None means 'excludes', never a
    position — decoupled from compare_values, whose job is to make any sort terminate."""
    if a is None or b is None:
        return None
    ka, kb = kind_of(a), kind_of(b)
    if ka != kb and "viper" not in (ka, kb):
        return None
    try:
        return compare_values(a, b)
    except TypeError:
        return None
