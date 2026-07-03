"""source — laziness / short-circuit / key-pushdown / single-use observed on rows() over a
FAKE AttachmentGetting with a get() counter (no database). The CommitState-only contract of
query() is pinned separately: a real CommitState is accepted, everything else rejected by
isinstance — CommitState is the sole type carrying the immutability the query is sound over.
"""
import itertools
import unittest

from dsviper import CommitState, CommitMutableState, Definitions

from dsviper_query import query, rows


class _Opt:
    def __init__(self, v):
        self._v = v

    def is_nil(self):
        return self._v is None

    def unwrap(self, encoded=True):
        return self._v


class _FakeGetting:
    def __init__(self, items):
        self._items = items
        self.get_calls = 0

    def keys(self, _attachment):
        return list(self._items)

    def get(self, _attachment, key):
        self.get_calls += 1
        return _Opt(self._items.get(key))


def _five():
    return _FakeGetting({"k%d" % i: {"v": i} for i in range(5)})


class TestRowsEngine(unittest.TestCase):
    """rows() over a frozen AttachmentGetting — the query engine."""

    def test_yields_pairs_and_skips_nil(self):
        ag = _FakeGetting({"a": {"v": 1}, "b": None, "c": {"v": 3}})
        self.assertEqual(list(rows(ag, None)), [("a", {"v": 1}), ("c", {"v": 3})])
        self.assertEqual(ag.get_calls, 3)

    def test_stays_lazy_islice_pulls_two(self):
        ag = _five()
        self.assertEqual(len(list(itertools.islice(rows(ag, None), 2))), 2)
        self.assertEqual(ag.get_calls, 2)

    def test_short_circuit_next_stops_at_first_match(self):
        ag = _five()
        self.assertEqual(next(kv for kv in rows(ag, None) if kv[1]["v"] == 2), ("k2", {"v": 2}))
        self.assertEqual(ag.get_calls, 3)

    def test_key_pushdown_rejects_before_get(self):
        ag = _five()
        out = list(rows(ag, None, key_pred=lambda k: k == "k3"))
        self.assertEqual(len(out), 1)
        self.assertEqual(ag.get_calls, 1)

    def test_single_use_generator_does_not_restart(self):
        gen = rows(_five(), None)
        self.assertEqual(len(list(gen)), 5)
        self.assertEqual(len(list(gen)), 0)


class TestQueryGate(unittest.TestCase):
    """query() accepts only an immutable CommitState."""

    def test_accepts_a_commit_state(self):
        cs = CommitState(Definitions().const())
        # Constructing the query does not consume the generator, so no attachment access yet.
        self.assertIsNotNone(query(cs, None))

    def test_rejects_a_mutable_state(self):
        cms = CommitMutableState(CommitState(Definitions().const()))
        with self.assertRaisesRegex(TypeError, "immutable CommitState"):
            query(cms, None)

    def test_rejects_a_look_alike(self):
        class LookAlike:
            def attachment_getting(self):
                return _FakeGetting({})

            def commit_id(self):
                return "c1"

        with self.assertRaisesRegex(TypeError, "immutable CommitState"):
            query(LookAlike(), None)

    def test_rejects_a_non_source(self):
        with self.assertRaisesRegex(TypeError, "immutable CommitState"):
            query(None, None)
        with self.assertRaisesRegex(TypeError, "immutable CommitState"):
            query(object(), None)


if __name__ == "__main__":
    unittest.main()
