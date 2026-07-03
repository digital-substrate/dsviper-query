"""match — the Mongo-like filter compiled to a predicate. Operators, combinators, dotted
paths, and strict compile-time errors. Equality is native `==` (type-aware), ordering
native `<` (total) — no canonicalKey.
"""
import unittest

from dsviper import ValueInt32, ValueInt64

from dsviper_query import match, get_field, MISSING


class TestImplicitEqualityAndOperators(unittest.TestCase):
    def setUp(self):
        self.docs = [
            {"status": "active", "age": 30, "addr": {"city": "paris"}},
            {"status": "idle", "age": 17},
            {"status": "active", "age": 50, "addr": {"city": "london"}},
        ]

    def _keep(self, spec):
        pred = match(spec)
        return [d["age"] for d in self.docs if pred(d)]

    def test_implicit_equality(self):
        self.assertEqual(self._keep({"status": "active"}), [30, 50])

    def test_and_of_fields(self):
        self.assertEqual(self._keep({"status": "active", "age": {"$gte": 40}}), [50])

    def test_order_operators(self):
        self.assertEqual(self._keep({"age": {"$gt": 20}}), [30, 50])
        self.assertEqual(self._keep({"age": {"$lte": 17}}), [17])

    def test_in_nin(self):
        self.assertEqual(self._keep({"status": {"$in": ["active"]}}), [30, 50])
        self.assertEqual(self._keep({"status": {"$nin": ["active"]}}), [17])

    def test_ne(self):
        self.assertEqual(self._keep({"status": {"$ne": "active"}}), [17])

    def test_dotted_path(self):
        self.assertEqual(self._keep({"addr.city": "london"}), [50])

    def test_exists(self):
        self.assertEqual(self._keep({"addr": {"$exists": True}}), [30, 50])
        self.assertEqual(self._keep({"addr": {"$exists": False}}), [17])

    def test_absent_field_never_matches_order(self):
        # age-less would be excluded; here all have age, so a missing 'addr.city' on doc 17:
        self.assertEqual(self._keep({"addr.city": {"$gt": "a"}}), [30, 50])

    def test_regex(self):
        self.assertEqual(self._keep({"status": {"$regex": "^act"}}), [30, 50])

    def test_where(self):
        self.assertEqual(self._keep({"age": {"$where": lambda v: v is not MISSING and v % 10 == 0}}), [30, 50])

    def test_not(self):
        self.assertEqual(self._keep({"age": {"$not": {"$gt": 20}}}), [17])


class TestCombinators(unittest.TestCase):
    def setUp(self):
        self.docs = [{"a": 1}, {"a": 2}, {"a": 3}]

    def _n(self, spec):
        pred = match(spec)
        return sum(1 for d in self.docs if pred(d))

    def test_or(self):
        self.assertEqual(self._n({"$or": [{"a": 1}, {"a": 3}]}), 2)

    def test_nor(self):
        self.assertEqual(self._n({"$nor": [{"a": 1}, {"a": 3}]}), 1)

    def test_top_level_not(self):
        self.assertEqual(self._n({"$not": {"a": {"$gt": 1}}}), 1)

    def test_empty_spec_matches_all(self):
        self.assertEqual(self._n({}), 3)


class TestNativeNumericTypes(unittest.TestCase):
    def test_wrapped_values_are_type_aware(self):
        # a wrapped operand is an equality literal; Int32(1) != Int64(1)
        self.assertTrue(match({"x": ValueInt32(1)})({"x": ValueInt32(1)}))
        self.assertFalse(match({"x": ValueInt32(1)})({"x": ValueInt64(1)}))


class TestStrictness(unittest.TestCase):
    def test_unknown_operator(self):
        with self.assertRaises(TypeError):
            match({"a": {"$bogus": 1}})

    def test_unknown_top_level_operator(self):
        with self.assertRaises(TypeError):
            match({"$bogus": []})

    def test_mixed_operator_and_plain_key(self):
        with self.assertRaises(TypeError):
            match({"a": {"$gt": 1, "plain": 2}})

    def test_combinator_operand_not_a_list(self):
        with self.assertRaises(TypeError):
            match({"$and": {"a": 1}})

    def test_in_operand_not_iterable(self):
        with self.assertRaises(TypeError):
            match({"a": {"$in": 5}})

    def test_where_operand_not_callable(self):
        with self.assertRaises(TypeError):
            match({"a": {"$where": 5}})

    def test_non_dict_spec(self):
        with self.assertRaises(TypeError):
            match(5)


class TestGetField(unittest.TestCase):
    def test_nested_dict(self):
        self.assertEqual(get_field({"a": {"b": 7}}, "a.b"), 7)

    def test_missing_is_MISSING(self):
        self.assertIs(get_field({"a": {}}, "a.b"), MISSING)
        self.assertIs(get_field({}, "x"), MISSING)


if __name__ == "__main__":
    unittest.main()
