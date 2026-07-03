"""Integration — query() over a REAL in-memory CommitDatabase. Exercises the read path
(CommitState.attachment_getting().keys()/get() -> ValueOptional -> unwrap) end to end, the
CommitState-only contract against a real CommitMutableState, and the verbs / DSL / match
over real wrapped ValueStructure documents. Needs dsviper (>= 1.2.18).
"""
import unittest

from dsviper import (CommitDatabase, CommitStateBuilder, CommitMutableState,
                     Definitions, NameSpace, Type, ValueUUId, TypeStructureDescriptor)

from dsviper_query import query, group_by, order_by, distinct, from_, match


def _build_schema():
    definitions = Definitions()
    namespace = NameSpace(ValueUUId.create(), "QueryIT")
    concept = definitions.create_concept(namespace, "Document")
    descriptor = TypeStructureDescriptor("Item")
    descriptor.add_field("city", Type.STRING)
    descriptor.add_field("score", Type.INT32)
    structure = definitions.create_structure(namespace, descriptor)
    item = definitions.create_attachment(namespace, "item", concept, structure)
    return definitions, item


_DEFS, _ITEM = _build_schema()
_DATA = [
    {"city": "Paris", "score": 30},
    {"city": "Lyon", "score": 10},
    {"city": "Paris", "score": 20},
    {"city": "Nice", "score": 50},
]


def _seed():
    db = CommitDatabase.create_in_memory()
    db.extend_definitions(_DEFS.const())
    mutable = CommitMutableState(CommitStateBuilder.initial_state(db))
    mutating = mutable.attachment_mutating()
    for row in _DATA:
        key = _ITEM.create_key()
        mutating.set(_ITEM, key, _ITEM.create_structure(row))
    commit_id = db.commit_mutations("seed", mutable)
    return db, mutable, CommitStateBuilder.state(db, commit_id)


class TestQueryOverRealDatabase(unittest.TestCase):
    def setUp(self):
        self.db, self.mutable, self.state = _seed()

    def tearDown(self):
        if self.db is not None and not self.db.is_closed():
            self.db.close()

    def test_one_pair_per_document(self):
        out = list(query(self.state, _ITEM))
        self.assertEqual(len(out), len(_DATA))
        for _key, doc in out:
            self.assertIsInstance(doc.at("city"), str)

    def test_chain_native_helpers(self):
        cities = sorted(doc.at("city") for _k, doc in query(self.state, _ITEM) if doc.at("score") > 15)
        self.assertEqual(cities, ["Nice", "Paris", "Paris"])

    def test_group_by_field(self):
        by_city = group_by((doc for _k, doc in query(self.state, _ITEM)), lambda doc: doc.at("city"))
        self.assertEqual(len(by_city), 3)
        paris = max(by_city.values(), key=len)
        self.assertTrue(all(doc.at("city") == "Paris" for doc in paris))

    def test_order_by_numeric_field(self):
        scores = [doc.at("score") for doc in
                  order_by((doc for _k, doc in query(self.state, _ITEM)), lambda doc: doc.at("score"))]
        self.assertEqual(scores, [10, 20, 30, 50])

    def test_distinct_collapses_equal_documents_without_hashkey(self):
        docs = [doc for _k, doc in query(self.state, _ITEM)]
        with_dup = docs + [docs[0]]
        self.assertEqual(len(list(distinct(with_dup))), len(_DATA))

    def test_rejects_the_mutable_source(self):
        with self.assertRaisesRegex(TypeError, "immutable CommitState"):
            query(self.mutable, _ITEM)


class TestDSLOverRealDocuments(unittest.TestCase):
    def setUp(self):
        self.db, _mutable, self.state = _seed()

    def tearDown(self):
        if self.db is not None and not self.db.is_closed():
            self.db.close()

    def _docs(self):
        return from_(query(self.state, _ITEM)).values()

    def test_match_filters_via_field_access(self):
        scores = sorted(doc.at("score") for doc in self._docs().where({"city": "Paris"}))
        self.assertEqual(scores, [20, 30])

    def test_match_comparison_on_field(self):
        cities = sorted(doc.at("city") for doc in self._docs().where({"score": {"$gt": 15}}))
        self.assertEqual(cities, ["Nice", "Paris", "Paris"])

    def test_match_on_missing_field(self):
        self.assertEqual(self._docs().where({"nope": {"$exists": True}}).count(), 0)
        self.assertEqual(from_(query(self.state, _ITEM)).values()
                         .where({"nope": {"$exists": False}}).count(), len(_DATA))

    def test_fluent_where_order_map(self):
        ordered = (self._docs()
                   .where({"score": {"$gte": 20}})
                   .order_by(lambda doc: doc.at("score"))
                   .map(lambda doc: doc.at("score"))
                   .to_list())
        self.assertEqual(ordered, [20, 30, 50])

    def test_predicate_and_spec_agree(self):
        by_spec = self._docs().where(match({"city": "Lyon"})).count()
        by_fn = (from_(query(self.state, _ITEM)).values()
                 .where(lambda doc: doc.at("city") == "Lyon").count())
        self.assertEqual(by_spec, by_fn)
        self.assertEqual(by_spec, 1)


if __name__ == "__main__":
    unittest.main()
