"""The shared dialect corpus: this implementation must answer exactly what the corpus says.

`tests/dialect_cases.json` is byte-identical in dsviper-node-query. Neither suite compares
itself to the other — each checks itself against the same written expectations, so the two
languages stay in agreement without either repository needing the other checked out.

Every case is an EDGE: absence versus nil, unrelated kinds, containers, dotted paths into
nothing. Two independent implementations never drift on `{"a": 1}` against `{"a": 1}`; they
drift on whether a missing field is nil, whether True is 1, and whether comparing a string
to a number answers or raises. Each of those was a real divergence between the twins.
"""
import json
import os
import unittest

from dsviper_query import match

CASES = json.load(open(os.path.join(os.path.dirname(__file__), "dialect_cases.json")))


class TestDialectConformance(unittest.TestCase):
    def test_corpus(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                # A filter must ANSWER, never raise — an exception here is a failure of the
                # same kind as a wrong answer, not an error to be reported differently.
                try:
                    got = bool(match(case["spec"])(case["doc"]))
                except Exception as error:
                    self.fail("raised {}: {}".format(type(error).__name__, error))
                self.assertEqual(got, case["expected"])

    def test_corpus_is_not_empty(self):
        # A corpus file that failed to load would make every assertion above vacuous.
        self.assertGreaterEqual(len(CASES), 30)


if __name__ == "__main__":
    unittest.main()
