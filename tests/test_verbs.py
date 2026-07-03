"""verbs — the stateful/relational family over REAL Viper values, keyed on the value
itself (no canonicalKey — Python set/dict key by __hash__+__eq__, so wrapped values and
their containers work directly). Proves the inversion of the Node bridges.
"""
import itertools
import unittest

from dsviper import Value, ValueInt32, ValueString

from dsviper_query import distinct, order_by, group_by, join, union, intersect, except_, to_dict


def _enc(seq):
    return [v.encoded() for v in seq]


class TestDistinct(unittest.TestCase):
    def test_collapses_value_equal_keeps_order(self):
        vals = [ValueInt32(3), ValueInt32(1), ValueInt32(3), ValueInt32(2)]
        self.assertEqual(_enc(distinct(vals)), [3, 1, 2])

    def test_equal_containers_collapse(self):
        self.assertEqual(len(list(distinct([Value.deduce({"a": 1}), Value.deduce({"a": 1})]))), 1)

    def test_stays_lazy(self):
        pulls = {"n": 0}

        def gen():
            for x in [1, 1, 2, 2, 3]:
                pulls["n"] += 1
                yield ValueInt32(x)

        first_two = list(itertools.islice(distinct(gen()), 2))
        self.assertEqual(len(first_two), 2)
        self.assertEqual(pulls["n"], 3)


class TestOrderBy(unittest.TestCase):
    def test_sorts_wrapped_values(self):
        self.assertEqual(_enc(order_by([ValueInt32(3), ValueInt32(1), ValueInt32(2)])), [1, 2, 3])

    def test_by_selector(self):
        rows = [("a", ValueInt32(30)), ("b", ValueInt32(10)), ("c", ValueInt32(20))]
        self.assertEqual([r[0] for r in order_by(rows, lambda r: r[1])], ["b", "c", "a"])

    def test_none_keys_sort_last(self):
        rows = [{"s": 2}, {"s": None}, {"s": 1}]
        self.assertEqual([r["s"] for r in order_by(rows, lambda r: r["s"])], [1, 2, None])

    def test_heterogeneous_trans_type_total(self):
        het = [Value.deduce("z"), Value.deduce(1), Value.deduce(True), Value.deduce([9])]
        self.assertEqual([v.type_code() for v in order_by(het)], ["bool", "int64", "string", "vector"])


class TestGroupBy(unittest.TestCase):
    def test_keys_on_the_value_directly(self):
        rows = [ValueString("a"), ValueString("b"), ValueString("a")]
        groups = group_by(rows, lambda v: v)
        self.assertEqual(len(groups), 2)
        self.assertEqual(len(groups[ValueString("a")]), 2)


class TestJoin(unittest.TestCase):
    def test_inner_join_on_value_key(self):
        left = [(ValueInt32(1), "L1"), (ValueInt32(2), "L2")]
        right = [(ValueInt32(2), "R2"), (ValueInt32(2), "R2b")]
        out = list(join(left, right, lambda l: l[0], lambda r: r[0], lambda l, r: (l[1], r[1])))
        self.assertEqual(out, [("L2", "R2"), ("L2", "R2b")])


class TestSetOps(unittest.TestCase):
    def setUp(self):
        self.a = [ValueInt32(1), ValueInt32(2), ValueInt32(3)]
        self.b = [ValueInt32(2), ValueInt32(4)]

    def test_union(self):
        self.assertEqual(sorted(_enc(union([ValueInt32(1)], [ValueInt32(1), ValueInt32(5)]))), [1, 5])

    def test_intersect(self):
        self.assertEqual(_enc(intersect(self.a, self.b)), [2])

    def test_except(self):
        self.assertEqual(sorted(_enc(except_(self.a, self.b))), [1, 3])


class TestToDict(unittest.TestCase):
    def test_wrapped_value_is_a_usable_key(self):
        d = to_dict([ValueInt32(7)], key_of=lambda v: v, value_of=lambda v: "x")
        self.assertEqual(d[ValueInt32(7)], "x")


if __name__ == "__main__":
    unittest.main()
