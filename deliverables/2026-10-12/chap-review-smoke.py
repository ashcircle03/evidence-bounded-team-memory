#!/usr/bin/env python3
"""Run five unchanged, fixture-free CHAP review test bodies from a pinned source checkout."""
from pathlib import Path
import argparse
import ast
import sys
import unittest

EXPECTED_COMMIT = "470b5ba95849dc9b6be65bd220a5d3799b393bcc"
TEST_NAMES = [
    "test_all_approve_requires_every_named_reviewer",
    "test_all_approve_ignores_a_duplicate_approval",
    "test_quorum_completes_at_n_distinct_approvers",
    "test_review_request_rejects_unhonorable_rule",
    "test_task_complete_refusal_mutates_nothing",
]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/private/tmp/collab-baseline-audit/chap"))
    args = parser.parse_args()
    root = args.source.resolve()
    sys.path.insert(0, str(root))
    from chap_coordinator import Coordinator, CoordinatorOptions

    source = root / "tests/test_review.py"
    tree = ast.parse(source.read_text())
    wanted = {"_rule_coord", *TEST_NAMES}
    body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    found = {node.name for node in body}
    if found != wanted:
        raise RuntimeError(f"Missing original test functions: {wanted - found}")
    module = ast.fix_missing_locations(ast.Module(body=body, type_ignores=[]))
    namespace = {"Coordinator": Coordinator, "CoordinatorOptions": CoordinatorOptions}
    exec(compile(module, str(source), "exec"), namespace)
    suite = unittest.TestSuite([
        unittest.FunctionTestCase(namespace[name], description=name) for name in TEST_NAMES
    ])
    print(f"Expected upstream commit: {EXPECTED_COMMIT}", flush=True)
    print("Original assert statements unchanged; five review tests only; no LLM calls.", flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    raise SystemExit(main())
