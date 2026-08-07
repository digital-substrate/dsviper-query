"""dsviper-query — a consumer-side query layer over the dsviper binding.

Native Python functional tools (generators, itertools, comprehensions, sorted/set/dict)
are expressive over the Viper value model; unlike the Node twin this package adds NO
bridge — Viper values carry __eq__/__hash__/__lt__, so set/dict/sorted operate on them
directly (value-identity and ordering come for free; there is no canonicalKey/hashKey).
On top sits an ergonomic layer — a fluent from_()/Query chain and a declarative
Mongo-like match() filter. It depends on dsviper but adds nothing to the binding, and
does not even load it: every module duck-types on the value protocol and the CommitState
read surface, so the package is pure and unit-tests without the binding.
"""
from .source import query, rows
from .order import compare_values
from .verbs import distinct, order_by, group_by, join, union, intersect, except_, to_dict
from .match import match, get_field, MISSING
from .tagged import to_tagged, predicate, no_key_field
from .fluent import from_, Query

__all__ = [
    "query", "rows",
    "compare_values",
    "distinct", "order_by", "group_by", "join", "union", "intersect", "except_", "to_dict",
    "match", "get_field", "MISSING",
    "to_tagged", "predicate", "no_key_field",
    "from_", "Query",
]
