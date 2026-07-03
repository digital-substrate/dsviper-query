"""match — a declarative, Mongo-like filter compiled to a plain predicate.

`match(spec)` returns `(doc) -> bool`. The spec maps a dotted field path to a literal
(implicit $eq) or an operator object ($gt, $in, …), with $and/$or/$not/$nor at any level.
Pure and duck-typed: equality is the value's native `==` (type-aware, so the same spec
filters wrapped Viper documents and already-decoded plain dicts alike) and ordering the
native `<` (total). No binding import, no canonicalKey — the Node twin's value-identity
token is unnecessary in Python.
"""
import re

from .order import compare_values

# Distinguishes an ABSENT field from a present None (JS undefined vs null). getField
# returns MISSING on a miss; $exists / order comparisons key off it.
MISSING = object()


# MARK: - value semantics (native `==`, type-aware)

def _values_equal(a, b):
    if a is MISSING or b is MISSING:
        return a is b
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


# MARK: - operator table

def _op_in(operand):
    tokens = set(_iterable_operand("$in", operand))
    return lambda value: value in tokens


def _op_nin(operand):
    tokens = set(_iterable_operand("$nin", operand))
    return lambda value: value not in tokens


def _op_regex(operand):
    pattern = operand if hasattr(operand, "search") else re.compile(operand)
    return lambda value: value is not MISSING and value is not None \
        and pattern.search(str(value)) is not None


def _op_where(operand):
    if not callable(operand):
        raise TypeError("match: $where expects a callable")
    return operand


def _op_not(operand, field):
    sub = _compile_condition(operand, field)
    return lambda value: not sub(value)


# Order comparisons require the field PRESENT and non-nil: a missing/None field never
# matches `> / >= / < / <=`, decoupled from compare_values' total order (nils sort last),
# so `{"score": {"$gt": 5}}` excludes a score-less document rather than treating an absent
# field as large.
def _present(value):
    return value is not MISSING and value is not None


_OPERATORS = {
    "$eq": lambda operand: lambda value: _values_equal(value, operand),
    "$ne": lambda operand: lambda value: not _values_equal(value, operand),
    "$gt": lambda operand: lambda value: _present(value) and compare_values(value, operand) > 0,
    "$gte": lambda operand: lambda value: _present(value) and compare_values(value, operand) >= 0,
    "$lt": lambda operand: lambda value: _present(value) and compare_values(value, operand) < 0,
    "$lte": lambda operand: lambda value: _present(value) and compare_values(value, operand) <= 0,
    "$in": lambda operand: _op_in(operand),
    "$nin": lambda operand: _op_nin(operand),
    "$exists": lambda operand: lambda value: (value is not MISSING) == bool(operand),
    "$regex": lambda operand: _op_regex(operand),
    "$where": lambda operand: _op_where(operand),
    # $not is compiled with the field accessor; handled specially below.
}


# MARK: - compilation

def _iterable_operand(op, operand):
    if isinstance(operand, (str, bytes)) or not hasattr(operand, "__iter__"):
        raise TypeError("match: {} expects an iterable of values".format(op))
    return operand


def _array_operand(op, operand):
    if not isinstance(operand, (list, tuple)):
        raise TypeError("match: {} expects a list of sub-specs".format(op))
    return operand


def _compile_condition(cond, field):
    """Compile the condition attached to one field. A dict whose keys are ALL operators
    ($…) -> AND of those operators; a dict with NO operator keys (or a scalar / list /
    wrapped value) -> implicit $eq literal. A dict that MIXES operator and plain keys is
    malformed (usually a typo'd operator) and throws."""
    if isinstance(cond, dict):
        keys = list(cond.keys())
        operators = [k for k in keys if isinstance(k, str) and k.startswith("$")]
        if operators and len(operators) != len(keys):
            raise TypeError(
                "match: a condition cannot mix operators and plain keys ({})".format(", ".join(map(str, keys))))
        if operators:
            tests = []
            for op in keys:
                if op == "$not":
                    tests.append(_op_not(cond[op], field))
                elif op in _OPERATORS:
                    tests.append(_OPERATORS[op](cond[op]))
                else:
                    raise TypeError("match: unknown operator {}".format(op))
            return lambda value: all(test(value) for test in tests)
    return _OPERATORS["$eq"](cond)


def _and_of(preds):
    return lambda doc: all(p(doc) for p in preds)


def _or_of(preds):
    return lambda doc: any(p(doc) for p in preds)


def _compile_spec(spec, field):
    """Compile a full spec (a field map with $and/$or/$nor/$not at the top) into a doc
    predicate. A callable spec passes through (escape hatch). A top-level $-key that is
    not a known combinator throws — never mistaken for a field name."""
    if callable(spec):
        return spec
    if not isinstance(spec, dict):
        raise TypeError("match(spec): spec must be a dict or a callable")
    clauses = []
    for key, operand in spec.items():
        if key == "$and":
            clauses.append(_and_of([_compile_spec(s, field) for s in _array_operand("$and", operand)]))
        elif key == "$or":
            clauses.append(_or_of([_compile_spec(s, field) for s in _array_operand("$or", operand)]))
        elif key == "$nor":
            any_ = _or_of([_compile_spec(s, field) for s in _array_operand("$nor", operand)])
            clauses.append(lambda doc, any_=any_: not any_(doc))
        elif key == "$not":
            sub = _compile_spec(operand, field)
            clauses.append(lambda doc, sub=sub: not sub(doc))
        elif isinstance(key, str) and key.startswith("$"):
            raise TypeError("match: unknown top-level operator {}".format(key))
        else:
            test = _compile_condition(operand, field)
            clauses.append(lambda doc, test=test, key=key: test(field(doc, key)))
    return _and_of(clauses)


def match(spec, *, field=get_field):
    """Compile a Mongo-like spec into a predicate (doc) -> bool. `field` overrides the
    path accessor (default get_field); useful when documents are (key, doc) pairs."""
    return _compile_spec(spec, field)
