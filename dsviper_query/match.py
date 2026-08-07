"""match — a declarative, Mongo-like filter compiled to a plain predicate.

`match(spec)` returns `(doc) -> bool`. The spec maps a dotted field path to a literal
(implicit $eq) or an operator object ($gt, $in, …), with $and/$or/$not/$nor at any level.
Pure and duck-typed: equality is the value's native `==` (type-aware, so the same spec
filters wrapped Viper documents and already-decoded plain dicts alike) and ordering the
native `<` (total). No binding import, no canonicalKey — the Node twin's value-identity
token is unnecessary in Python.

The dialect itself lives in `tagged.py`: `match` is `predicate(to_tagged(spec))`. That
composition is what keeps a single parse of the dialect in this package — a consumer
that needs the parsed filter as DATA (to send it somewhere) calls `to_tagged` and gets
the same tree this predicate is built from, rather than reimplementing the dialect.
"""
from .tagged import MISSING, get_field, no_key_field, predicate, to_tagged


def match(spec, *, field=get_field, key_field=no_key_field):
    """Compile a Mongo-like spec into a predicate (doc) -> bool. `field` overrides the
    path accessor (default get_field); useful when documents are (key, doc) pairs.
    `key_field` resolves `_id`, and is only consulted by a spec that tests it."""
    return predicate(to_tagged(spec), field=field, key_field=key_field)


__all__ = ["match", "get_field", "MISSING"]
