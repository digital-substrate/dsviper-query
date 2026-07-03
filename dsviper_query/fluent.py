"""Query — a fluent, lazy wrapper that chains the verbs and native functional tools.

`from_(iterable)` wraps any iterable (typically the (key, doc) stream from
`query(state, att)`) into a chainable Query. The stateless spine (where/map/take/…) stays
lazy on generators and itertools; the stateful verbs (distinct/order_by/…) reuse the free
functions and return a Query so chaining continues; terminals (to_list/group_by/first/…)
consume it. A Query wraps ONE iterator and is single-use, like a generator — re-derive
from the source to iterate again. Optional sugar over the free functions; the Pythonic
path is comprehensions over query().
"""
import itertools

from .verbs import distinct, order_by, group_by, join, union, intersect, except_, to_dict
from .match import match


def from_(iterable):
    """Wrap an iterable into a chainable, single-use Query."""
    return Query(iterable)


class Query:
    __slots__ = ("_iterator", "_consumed")

    def __init__(self, iterable):
        self._iterator = iter(iterable)
        self._consumed = False

    def _take(self):
        """Hand out the underlying iterator exactly once. A Query wraps a single lazy
        iterator, so a second operation would silently see an exhausted (or half-consumed
        shared) stream. Fail loudly; re-derive a fresh Query from the source instead."""
        if self._consumed:
            raise RuntimeError(
                "Query already consumed — a Query is single-use. Derive a fresh one from "
                "the source (e.g. from_(query(state, att))) for each chain.")
        self._consumed = True
        return self._iterator

    def __iter__(self):
        return self._take()

    # MARK: - lazy spine

    def where(self, spec_or_pred):
        """Filter by a predicate callable or a Mongo-like spec dict (compiled via match)."""
        predicate = spec_or_pred if callable(spec_or_pred) else match(spec_or_pred)
        return Query(filter(predicate, self._take()))

    def filter(self, predicate):
        return Query(filter(predicate, self._take()))

    def map(self, fn):
        return Query(map(fn, self._take()))

    def flat_map(self, fn):
        return Query(itertools.chain.from_iterable(map(fn, self._take())))

    def take(self, limit):
        return Query(itertools.islice(self._take(), limit))

    def drop(self, count):
        return Query(itertools.islice(self._take(), count, None))

    def tap(self, fn):
        """Peek at each item without altering the stream (debug / side effects)."""
        def peek(item):
            fn(item)
            return item
        return Query(map(peek, self._take()))

    # MARK: - (key, doc) pair helpers

    def keys(self):
        return Query(key for key, _ in self._take())

    def values(self):
        return Query(value for _, value in self._take())

    # MARK: - stateful verbs (return a Query for further chaining)

    def distinct(self, key_of=None):
        return Query(distinct(self._take()) if key_of is None else distinct(self._take(), key_of))

    def order_by(self, *selectors):
        return Query(order_by(self._take(), *selectors))

    def join(self, right, left_key, right_key, result):
        return Query(join(self._take(), right, left_key, right_key, result))

    def union(self, other):
        return Query(union(self._take(), other))

    def intersect(self, other):
        return Query(intersect(self._take(), other))

    def except_(self, other):
        return Query(except_(self._take(), other))

    # MARK: - terminals (consume the iterator)

    def group_by(self, key_of):
        return group_by(self._take(), key_of)

    def to_dict(self, key_of, value_of=None):
        return to_dict(self._take(), key_of) if value_of is None else to_dict(self._take(), key_of, value_of)

    def to_list(self):
        return list(self._take())

    def reduce(self, reducer, *initial):
        import functools
        return functools.reduce(reducer, self._take(), *initial)

    def for_each(self, fn):
        for item in self._take():
            fn(item)

    def first(self, default=None):
        return next(self._take(), default)

    def find(self, predicate, default=None):
        return next(filter(predicate, self._take()), default)

    def some(self, predicate):
        return any(predicate(item) for item in self._take())

    def every(self, predicate):
        return all(predicate(item) for item in self._take())

    def count(self):
        return sum(1 for _ in self._take())
