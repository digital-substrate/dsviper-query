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
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dsviper_query import match  # noqa: E402

CASES = json.load(open(os.path.join(os.path.dirname(__file__), "dialect_cases.json")))

PASS, FAIL = [], []


def check(case):
    name = case["id"]
    try:
        got = bool(match(case["spec"])(case["doc"]))
    except Exception as error:            # a filter must answer, never raise
        FAIL.append("{}: raised {}".format(name, type(error).__name__))
        return
    if got == case["expected"]:
        PASS.append(name)
    else:
        FAIL.append("{}: expected {}, got {}".format(name, case["expected"], got))


for case in CASES:
    check(case)

for failure in FAIL:
    print("  x " + failure)
print("=" * 52)
print("PASS {}  /  FAIL {}".format(len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
