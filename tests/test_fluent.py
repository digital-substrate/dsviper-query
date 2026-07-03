"""fluent — the Query DSL: lazy spine, pair helpers, stateful verbs, terminals, and the
single-use guard. `where` accepts a predicate or a Mongo-like spec (compiled via match).
"""
import unittest

from dsviper_query import from_


def _pairs():
    return [("k0", {"g": 1, "n": "a"}), ("k1", {"g": 2, "n": "b"}), ("k2", {"g": 1, "n": "c"})]


class TestSpine(unittest.TestCase):
    def test_where_pred_values_map(self):
        out = (from_(_pairs()).where(lambda kv: kv[1]["g"] == 1).values().map(lambda d: d["n"]).to_list())
        self.assertEqual(out, ["a", "c"])

    def test_where_spec_compiles_match(self):
        out = from_(_pairs()).values().where({"g": {"$gt": 1}}).to_list()
        self.assertEqual(out, [{"g": 2, "n": "b"}])

    def test_filter_take_drop(self):
        self.assertEqual(from_(range(10)).filter(lambda x: x % 2 == 0).take(2).to_list(), [0, 2])
        self.assertEqual(from_(range(5)).drop(3).to_list(), [3, 4])

    def test_flat_map(self):
        self.assertEqual(from_([[1, 2], [3]]).flat_map(lambda xs: xs).to_list(), [1, 2, 3])

    def test_keys_values(self):
        self.assertEqual(from_(_pairs()).keys().to_list(), ["k0", "k1", "k2"])
        self.assertEqual(from_(_pairs()).values().first(), {"g": 1, "n": "a"})

    def test_tap_does_not_alter(self):
        seen = []
        out = from_([1, 2, 3]).tap(seen.append).to_list()
        self.assertEqual(out, [1, 2, 3])
        self.assertEqual(seen, [1, 2, 3])


class TestStatefulVerbs(unittest.TestCase):
    def test_distinct(self):
        self.assertEqual(from_([1, 1, 2, 3, 3]).distinct().to_list(), [1, 2, 3])

    def test_order_by(self):
        out = from_(_pairs()).order_by(lambda kv: kv[1]["n"]).keys().to_list()
        self.assertEqual(out, ["k0", "k1", "k2"])

    def test_group_by_terminal(self):
        groups = from_(_pairs()).values().group_by(lambda d: d["g"])
        self.assertEqual(len(groups), 2)
        self.assertEqual(len(groups[1]), 2)

    def test_join(self):
        left = [("a", 1)]
        out = from_(left).join([("a", 9)], lambda l: l[0], lambda r: r[0], lambda l, r: (l[1], r[1])).to_list()
        self.assertEqual(out, [(1, 9)])

    def test_set_ops(self):
        self.assertEqual(sorted(from_([1, 2, 3]).intersect([2, 4]).to_list()), [2])
        self.assertEqual(sorted(from_([1, 2, 3]).except_([2]).to_list()), [1, 3])
        self.assertEqual(sorted(from_([1]).union([1, 5]).to_list()), [1, 5])


class TestTerminals(unittest.TestCase):
    def test_first_and_default(self):
        self.assertEqual(from_([7, 8]).first(), 7)
        self.assertIsNone(from_([]).first())

    def test_find(self):
        self.assertEqual(from_([1, 2, 3]).find(lambda x: x == 2), 2)

    def test_some_every(self):
        self.assertTrue(from_([1, 2, 3]).some(lambda x: x == 2))
        self.assertFalse(from_([1, 2, 3]).every(lambda x: x < 3))

    def test_count(self):
        self.assertEqual(from_(_pairs()).count(), 3)

    def test_reduce(self):
        self.assertEqual(from_([1, 2, 3, 4]).reduce(lambda a, x: a + x, 0), 10)

    def test_to_dict(self):
        d = from_(_pairs()).to_dict(lambda kv: kv[0], lambda kv: kv[1]["n"])
        self.assertEqual(d, {"k0": "a", "k1": "b", "k2": "c"})

    def test_for_each(self):
        seen = []
        from_([1, 2]).for_each(seen.append)
        self.assertEqual(seen, [1, 2])


class TestSingleUse(unittest.TestCase):
    def test_second_terminal_raises(self):
        q = from_(_pairs())
        q.to_list()
        with self.assertRaisesRegex(RuntimeError, "already consumed"):
            q.to_list()

    def test_forking_two_chains_raises(self):
        q = from_(_pairs())
        q.map(lambda x: x)
        with self.assertRaisesRegex(RuntimeError, "already consumed"):
            q.filter(lambda x: True)

    def test_iterating_consumes(self):
        q = from_([1, 2, 3])
        self.assertEqual(list(q), [1, 2, 3])
        with self.assertRaisesRegex(RuntimeError, "already consumed"):
            list(q)


if __name__ == "__main__":
    unittest.main()
