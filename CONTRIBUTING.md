# Contributing to dsviper-query

Thanks for your interest in contributing.

## Reporting issues

Use [GitHub Issues](https://github.com/digital-substrate/dsviper-query/issues).
Useful reports include the `dsviper-query` and `dsviper` versions, your Python version, and a
minimal reproducer (ideally a failing test).

## Submitting pull requests

1. Fork the repository and create a feature branch from the default branch
   (see the project's branch policy).
2. Keep the value-protocol modules pure: `order.py`, `verbs.py`, `match.py` and `fluent.py`
   build only on native Python tools and the value dunders (`==`/`hash`/`<`), so they need no
   binding and unit-test on plain data. Only `source.py` imports the binding — for
   `isinstance(state, CommitState)`, because `CommitState` is the sole type carrying the
   immutability the query is sound over. The laziness of `query` is observed on `rows()` over a
   **fake** `AttachmentGetting` with a `get()` counter; the `CommitState`-only gate is checked
   on a real one.
3. Add tests under `tests/` with the built-in `unittest` runner; run
   `python -m unittest discover -s tests`. Tests that build a real `CommitState` /
   `CommitDatabase` need the binding (`dsviper`) installed.

## Design notes

This is a **consumer-side** layer: it adds nothing to the binding. Native Python functional
tools are the query surface; the package supplies only the ergonomic `from_()/Query` chain and
the declarative `match()` filter as sugar. Unlike the Node twin, **no value-identity or
ordering bridge is needed** — Python's `set`/`dict`/`sorted` key/compare Viper values directly
through `__hash__`/`__eq__`/`__lt__` (the Node `canonicalKey`/`hashKey` has no Python twin).

`query()` accepts **only an immutable `CommitState`** — a database at a fixed `commit_id`, whose
`keys()`/`get()` see one frozen snapshot. Mutable sources are rejected by design (no consistent
snapshot at this layer); snapshot to a `CommitState` first.

## Requirements

Python >= 3.10; `dsviper` >= 1.2.23.

## License

By contributing you agree your contributions are licensed under the project's MIT License
(inbound = outbound). No CLA required.
