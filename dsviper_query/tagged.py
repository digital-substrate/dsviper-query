"""tagged — the canonical filter form, and the two directions around it.

`to_tagged(spec)` turns the Mongo-like dialect into a tagged tree; `predicate(tree)`
turns a tagged tree into a `(doc) -> bool`. `match(spec)` is their composition, so the
dialect is parsed in ONE place and the very same tree is what a client can send to a
server — no second dialect implementation on the transport side.

The tree is plain data:

    {"op": "and"|"or", "args": [ … ]}
    {"op": "not", "arg": { … }}
    {"op": "eq"|"ne"|"gt"|"gte"|"lt"|"lte"|"in"|"nin"|"exists"|"regex",
     "path": "a.b",            # or "key": "instance" for a key field
     "value": …}

One node is deliberately NOT data — `{"op": "where", "fn": <callable>}`. That is why
`$where` cannot cross a transport: it does not serialise, so a wire rejects it by
construction instead of by a rule someone has to remember.
"""
import re

from .order import kind_of, ordered

# Distinguishes an ABSENT field from a present None (JS undefined vs null). get_field
# returns MISSING on a miss; $exists / order comparisons key off it.
MISSING = object()

_LEAF_OPS = frozenset(["eq", "ne", "gt", "gte", "lt", "lte", "in", "nin", "exists", "regex"])


# MARK: - value semantics (native `==`, type-aware)

def _values_equal(a, b):
    # An absent field and a nil one are the same answer to "is this set?", so `{"a": None}`
    # matches a document without `a` — a Viper optional left unset IS nil.
    if a is MISSING or a is None or b is MISSING or b is None:
        return (a is MISSING or a is None) and (b is MISSING or b is None)
    ka, kb = kind_of(a), kind_of(b)
    if "viper" in (ka, kb):
        return a == b          # a wrapped value's own relation is authoritative
    if ka != kb:
        return False           # True is not 1 here, whatever Python thinks
    return a == b


# MARK: - field access (get_in for wrapped, nested for native)

def get_field(doc, path):
    """Resolve a dotted (or sequence) path against a document. A native dict is walked
    key by key; a wrapped Viper value is read through get_in / at at its default
    projection (a scalar leaf comes back native). Returns MISSING on any miss."""
    parts = list(path) if isinstance(path, (list, tuple)) else str(path).split(".")
    get_in = getattr(doc, "get_in", None)
    if callable(get_in):
        try:
            return get_in(parts)
        except Exception:
            return MISSING
    current = doc
    for part in parts:
        if isinstance(current, dict):
            if part not in current:
                return MISSING
            current = current[part]
        elif current is None or current is MISSING:
            return MISSING
        else:
            at = getattr(current, "at", None)
            if callable(at):
                try:
                    current = at(part)
                    continue
                except Exception:
                    return MISSING
            current = getattr(current, part, MISSING)
            if current is MISSING:
                return MISSING
    return current


def no_key_field(_doc, name):
    """The default key accessor: a plain document has no key fields. A caller that
    filters (key, document) pairs — a server resolving `_id` — passes its own."""
    raise TypeError(
        "predicate: this tree tests the key field {!r}, but no key accessor was given "
        "(pass key_field=…)".format(name))


# MARK: - dialect -> tagged tree

def _slot(field_name):
    """`_id` designates the document's key, every other name a document path."""
    return {"key": "instance"} if field_name == "_id" else {"path": field_name}


def _conjoin(nodes):
    if len(nodes) == 1:
        return nodes[0]
    return {"op": "and", "args": nodes}


def _array_operand(op, operand):
    if not isinstance(operand, (list, tuple)):
        raise TypeError("match: {} expects a list of sub-specs".format(op))
    return operand


def _condition_to_tagged(cond, slot):
    """One field's condition. A dict whose keys are ALL operators ($…) -> AND of them; a
    dict with NO operator key (or a scalar / list / wrapped value) -> implicit $eq. A dict
    that MIXES operator and plain keys is malformed (usually a typo'd operator)."""
    if isinstance(cond, dict):
        keys = list(cond.keys())
        operators = [k for k in keys if isinstance(k, str) and k.startswith("$")]
        if operators and len(operators) != len(keys):
            raise TypeError("match: a condition cannot mix operators and plain keys ({})"
                            .format(", ".join(map(str, keys))))
        if operators:
            nodes = []
            for op in keys:
                if op == "$not":
                    nodes.append({"op": "not", "arg": _condition_to_tagged(cond[op], slot)})
                elif op == "$where":
                    if not callable(cond[op]):
                        raise TypeError("match: $where expects a callable")
                    nodes.append(dict(slot, op="where", fn=cond[op]))
                elif op[1:] in _LEAF_OPS:
                    nodes.append(dict(slot, op=op[1:], value=cond[op]))
                else:
                    raise TypeError("match: unknown operator {}".format(op))
            return _conjoin(nodes)
    return dict(slot, op="eq", value=cond)


def to_tagged(spec):
    """Compile a Mongo-like spec into the canonical tagged tree. A callable spec becomes
    a `where` node (the escape hatch), which is the one node that cannot be serialised."""
    if callable(spec):
        return {"op": "where", "fn": spec}
    if not isinstance(spec, dict):
        raise TypeError("match(spec): spec must be a dict or a callable")
    nodes = []
    for key, operand in spec.items():
        if key == "$and":
            nodes.append({"op": "and", "args": [to_tagged(s) for s in _array_operand("$and", operand)]})
        elif key == "$or":
            nodes.append({"op": "or", "args": [to_tagged(s) for s in _array_operand("$or", operand)]})
        elif key == "$nor":
            nodes.append({"op": "not", "arg": {
                "op": "or", "args": [to_tagged(s) for s in _array_operand("$nor", operand)]}})
        elif key == "$not":
            nodes.append({"op": "not", "arg": to_tagged(operand)})
        elif isinstance(key, str) and key.startswith("$"):
            raise TypeError("match: unknown top-level operator {}".format(key))
        else:
            nodes.append(_condition_to_tagged(operand, _slot(key)))
    return {"op": "and", "args": nodes} if len(nodes) != 1 else nodes[0]


# MARK: - tagged tree -> predicate

# Membership walks the operand rather than hashing it into a set: a document field can
# be a list or a dict, which no set will hold, and a filter must answer instead of raising.
def _op_in(operand):
    values = list(_iterable_operand("$in", operand))
    return lambda value: any(_values_equal(value, v) for v in values)


def _op_nin(operand):
    values = list(_iterable_operand("$nin", operand))
    return lambda value: not any(_values_equal(value, v) for v in values)


def _op_regex(operand):
    pattern = operand if hasattr(operand, "search") else re.compile(operand)
    return lambda value: value is not MISSING and value is not None \
        and pattern.search(str(value)) is not None


def _iterable_operand(op, operand):
    if isinstance(operand, (str, bytes)) or not hasattr(operand, "__iter__"):
        raise TypeError("match: {} expects an iterable of values".format(op))
    return operand


# Order comparisons require the field PRESENT and non-nil: a missing/None field never
# matches `> / >= / < / <=`, decoupled from compare_values' total order (nils sort last),
# so `{"score": {"$gt": 5}}` excludes a score-less document rather than treating an absent
# field as large.
def _present(value):
    return value is not MISSING and value is not None


def _order_test(accept):
    """An order operator: the field must be present, and the two values must actually be
    ordered. Unrelated kinds exclude the document — they never take a position."""
    def build(operand):
        def test(value):
            if not _present(value):
                return False
            c = ordered(value, operand)
            return c is not None and accept(c)
        return test
    return build


_TESTS = {
    "eq": lambda operand: lambda value: _values_equal(value, operand),
    "ne": lambda operand: lambda value: not _values_equal(value, operand),
    "gt": _order_test(lambda c: c > 0),
    "gte": _order_test(lambda c: c >= 0),
    "lt": _order_test(lambda c: c < 0),
    "lte": _order_test(lambda c: c <= 0),
    "in": _op_in,
    "nin": _op_nin,
    "exists": lambda operand: lambda value: (value is not MISSING) == bool(operand),
    "regex": _op_regex,
}


def predicate(tree, *, field=get_field, key_field=no_key_field):
    """Compile a tagged tree into a predicate (doc) -> bool. `field` overrides the path
    accessor (default get_field); `key_field` resolves a node's key field, and is only
    consulted by a tree that tests one."""
    if not isinstance(tree, dict) or "op" not in tree:
        raise TypeError("predicate(tree): expected a tagged node, got {!r}".format(tree))

    op = tree["op"]
    if op == "and":
        subs = [predicate(a, field=field, key_field=key_field) for a in tree["args"]]
        return lambda doc: all(s(doc) for s in subs)
    if op == "or":
        subs = [predicate(a, field=field, key_field=key_field) for a in tree["args"]]
        return lambda doc: any(s(doc) for s in subs)
    if op == "not":
        sub = predicate(tree["arg"], field=field, key_field=key_field)
        return lambda doc: not sub(doc)

    # A leaf reads its slot, then applies its test to that one value. A `where` node with
    # no slot takes the whole document (the top-level escape hatch); with a slot it takes
    # the field's value, matching the dialect's per-field $where.
    read = ((lambda doc, name=tree["key"]: key_field(doc, name)) if "key" in tree
            else (lambda doc, path=tree["path"]: field(doc, path)) if "path" in tree
            else None)

    if op == "where":
        fn = tree["fn"]
        if not callable(fn):
            raise TypeError("predicate: a where node needs a callable 'fn'")
        return fn if read is None else (lambda doc: bool(fn(read(doc))))

    if op not in _TESTS:
        raise TypeError("predicate: unknown op {!r}".format(op))
    if read is None:
        raise TypeError("predicate: node {!r} needs a 'path' or a 'key'".format(op))
    test = _TESTS[op](tree.get("value"))
    return lambda doc: test(read(doc))
