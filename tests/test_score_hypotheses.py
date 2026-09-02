from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ya-rk-structure-codex" / "scripts"
sys.path.insert(0, str(SCRIPTS))
SCRIPT = SCRIPTS / "score_hypotheses.py"
EXAMPLE = ROOT / "skills" / "ya-rk-structure-codex" / "examples" / "hypothesis-blueprint.example.json"
SPEC = importlib.util.spec_from_file_location("hypothesis_scorer", SCRIPT)
assert SPEC and SPEC.loader
scorer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scorer)


def blueprint() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


class HypothesisScoringTests(unittest.TestCase):
    def test_formula_inverts_risk(self) -> None:
        low_risk = {"impact": 3, "confidence": 3, "reach_data": 3, "ease": 3, "isolation": 3, "risk": 1}
        high_risk = dict(low_risk, risk=5)
        self.assertGreater(scorer.score_priority(low_risk), scorer.score_priority(high_risk))

    def test_normative_example_score_is_deterministic(self) -> None:
        priority = blueprint()["hypotheses"][0]["prioritization"]
        self.assertEqual(3.67, scorer.score_priority(priority))

    def test_ranking_is_descending(self) -> None:
        data = blueprint()
        second = copy.deepcopy(data["hypotheses"][0])
        second["id"] = "HYP-002"
        second["prioritization"].update({"impact": 5, "confidence": 5, "reach_data": 5, "ease": 5, "isolation": 5, "risk": 1})
        data["hypotheses"].append(second)
        ranked = scorer.rank_hypotheses(data)
        self.assertEqual(["HYP-002", "HYP-001"], [item["id"] for item in ranked])

    def test_ties_are_stable_by_id(self) -> None:
        data = blueprint()
        second = copy.deepcopy(data["hypotheses"][0])
        second["id"] = "HYP-000"
        data["hypotheses"].append(second)
        ranked = scorer.rank_hypotheses(data)
        self.assertEqual(["HYP-000", "HYP-001"], [item["id"] for item in ranked])

    def test_table_discloses_all_score_inputs(self) -> None:
        table = scorer.render_table(scorer.rank_hypotheses(blueprint()))
        self.assertIn("impact\tconfidence\treach\tease\tisolation\trisk", table)
        self.assertIn("HYP-001", table)


if __name__ == "__main__":
    unittest.main()
