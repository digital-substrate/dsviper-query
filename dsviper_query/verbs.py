"""The stateful / relational verbs, over stock Python functional tools.

The INVERSION of the Node twin: Node keys native Map/Set on a `canonicalKey` primitive
token because JS collections key by identity (SameValueZero) and call no equals hook.
Python's set/dict call __hash__ AND __eq__, so wrapped Viper values key **by value**
directly — no canonical token, no bridge. The default key selector is therefore the
value itself. Ordering rides `compare_values` (the native `<`, total). The stateless
spine (filter/map/take/find/reduce/…) needs nothing here — it is stock comprehensions,
itertools and generators straight on query()/rows().
"""
import itertools
from collections import defaultdict
from functools import cmp_to_key

from .order import compare_values

_IDENTITY = lambda item: item


# MARK: - distinct (lazy)

def distinct(iterable, key_of=_IDENTITY):
    """A seen-set filters as it pulls, so distinct stays lazy: a downstream islice(n)
    stops once n distinct items have been seen. Keys on the value itself by default
    (values are hashable + type-aware)."""
    seen = set()
    for item in iterable:
        token = key_of(item)
        if token in seen:
            continue
        seen.add(token)
        yield item


# MARK: - ordering (barrier)

def order_by(iterable, *selectors):
    """order_by(iterable, sel1, sel2, …) — sort by one or more key selectors (thenBy is
    just a further selector). With no selector, orders the items themselves. Materialises
    (sort is a barrier) and is stable. Ordering rides compare_values (the total order),
    so None keys sort last and heterogeneous wrapped values sort deterministically."""
    keys = selectors or (_IDENTITY,)

    def compare(a, b):
        for select in keys:
            c = compare_values(select(a), select(b))
            if c:
                return c
        return 0

    return sorted(iterable, key=cmp_to_key(compare))


# MARK: - grouping (barrier)

def group_by(iterable, key_of):
    """group_by(iterable, key_of) — buckets by key_of(item), keyed on the VALUE directly
    (no primitive token — the wall does not exist in Python). Returns dict[key, list];
    value-equal group keys merge. Bucket values stay as the items."""
    groups = defaultdict(list)
    for item in iterable:
        groups[key_of(item)].append(item)
    return dict(groups)


# MARK: - join (barrier on the right, lazy on the left)

def join(left, right, left_key, right_key, result):
    """Builds a lookup dict[key, right list] over the right side (the barrier), then
    streams the left side, yielding result(l, r) for each match. An inner join."""
    index = defaultdict(list)
    for r in right:
        index[right_key(r)].append(r)
    for l in left:
        for r in index.get(left_key(l), ()):
            yield result(l, r)


# MARK: - set operations (by value)

def union(a, b):
    """Every distinct item across both, by value. Lazy (distinct's seen-set)."""
    return distinct(itertools.chain(a, b))


def intersect(a, b):
    """Distinct items of `a` whose value also appears in `b`."""
    in_b = set(b)
    seen = set()
    for item in a:
        if item not in in_b or item in seen:
            continue
        seen.add(item)
        yield item


def except_(a, b):
    """Distinct items of `a` whose value does NOT appear in `b`."""
    in_b = set(b)
    seen = set()
    for item in a:
        if item in in_b or item in seen:
            continue
        seen.add(item)
        yield item


# MARK: - to_dict (barrier)

def to_dict(iterable, key_of, value_of=_IDENTITY):
    """Builds a dict[key_of(item), value_of(item)]. A wrapped ValueKey is a usable key by
    value (no primitive token needed — the Node canonicalKey is unnecessary here)."""
    return {key_of(item): value_of(item) for item in iterable}
