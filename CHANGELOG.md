# Changelog — dsviper-query

All notable changes to this package. Format: [Keep a Changelog](https://keepachangelog.com/),
[SemVer](https://semver.org/).

## [Unreleased]

### Added

- Initial consumer-side query layer over the `dsviper` binding — the Python twin of
  `@digitalsubstrate/dsviper-query`, **without its bridges**: Viper values carry
  `__eq__`/`__hash__`/`__lt__`, so `set`/`dict`/`sorted`/`itertools` operate on them directly
  (no `canonicalKey`/`hashKey`; the JS identity wall does not exist in Python).
- `query(state, attachment, *, key_pred=None, encoded=True)` — a lazy `(key, document)`
  generator over an immutable `CommitState`; nil-skipped, with `key_pred` key-pushdown. Only a
  `CommitState` is accepted (it is the sole type carrying the immutability the scan is sound
  over — `isinstance(state, CommitState)`); a mutable source is rejected, snapshot to a
  `CommitState` first.
- `rows(attachment_getting, attachment, …)` — the lazy engine given an `AttachmentGetting`
  directly (the testable seam behind `query`).
- Verbs (stdlib one-liners on the values): `distinct`, `order_by`, `group_by`, `join`,
  `union`, `intersect`, `except_`, `to_dict`. `order_by` rides the runtime's trans-type total
  order via native `<`; `None` keys sort last.
- DSL — `from_(iterable)` / `Query`, a fluent lazy chain over the verbs and the functional
  spine (`where`/`map`/`take`/`distinct`/`order_by`/`group_by`/`join`/set-ops/terminals;
  `keys()`/`values()` pair projections; single-use).
- DSL — `match(spec)`, a declarative Mongo-like filter compiled to a `(doc) -> bool` predicate
  (implicit equality, `$eq $ne $gt $gte $lt $lte $in $nin $exists $regex $not $where`,
  combinators `$and $or $nor $not`; dotted paths). Also accepted directly by `Query.where`.
  Strict: a malformed spec (unknown operator, unknown top-level `$`-combinator, operator/plain
  key mix, or ill-typed operand) raises at compile time instead of silently matching nothing.
- `compare_values(a, b)` and `get_field(doc, path)` exposed as building blocks.

### Requirements

- Python >= 3.10.
- `dsviper` >= 1.2.23 (an immutable `CommitState`; the trans-type total order that `order_by` /
  `$gt` ride dates from 1.2.18).
