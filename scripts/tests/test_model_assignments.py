import copy
import json
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import model_assignments


def load(name):
    return json.loads((ROOT / "policy" / name).read_text(encoding="utf-8"))


class ModelAssignmentsTests(unittest.TestCase):
    def setUp(self):
        self.assignments = load("model-assignments.json")
        self.coverage = load("model-promotion-coverage.json")

    def row(self, data, cid):
        return next(r for r in data["assignments"] if r["capability_id"] == cid)

    def test_committed_file_is_valid(self):
        self.assertEqual([], model_assignments.validate(self.assignments, self.coverage))

    def test_every_coverage_capability_has_an_assignment(self):
        ids = {r["capability_id"] for r in self.assignments["assignments"]}
        self.assertEqual({c["id"] for c in self.coverage["capabilities"]}, ids)

    def test_banned_model_is_rejected_outside_an_exemption(self):
        data = copy.deepcopy(self.assignments)
        row = self.row(data, "postmortem-drafting")
        row["approved_model"] = "llama3.1:8b"
        errors = model_assignments.validate(data, self.coverage)
        self.assertTrue(any("banned" in e for e in errors))

    def test_promoted_model_needs_a_promotion_record(self):
        data = copy.deepcopy(self.assignments)
        self.row(data, "postmortem-drafting")["approved_model"] = "qwen3.5-mtp"
        errors = model_assignments.validate(data, self.coverage)
        self.assertTrue(any("no promotion record" in e for e in errors))

    def test_direct_route_is_required(self):
        data = copy.deepcopy(self.assignments)
        self.row(data, "watch-concierge")["direct_route"] = False
        errors = model_assignments.validate(data, self.coverage)
        self.assertTrue(any("direct_route" in e for e in errors))

    def test_missing_capability_is_reported(self):
        data = copy.deepcopy(self.assignments)
        data["assignments"] = [r for r in data["assignments"] if r["capability_id"] != "watch-concierge"]
        errors = model_assignments.validate(data, self.coverage)
        self.assertTrue(any("watch-concierge has no assignment" in e for e in errors))

    def test_drift_classifies_ok_gap_and_drift(self):
        sources = {
            ("atlas-postmortem", "src/atlas_postmortem/config.py"): 'x = os.environ.get("ATLAS_PM_MODEL", "llama3.1:8b")\nenv("ATLAS_PM_OLLAMA_TIMEOUT", 600)',
            ("atlas-postmortem", "src/atlas_postmortem/ollama.py"): '"think": False,\n"temperature": 0.0,',
            ("atlas-corpus", "app/config.py"): 'answer_model: str = "qwen3.5-mtp"\nanswer_openai_model: str = "qwen3:14b"\nanswer_openai_max_tokens: int = 140',
        }
        results = model_assignments.drift(
            self.assignments, lambda repo, path: sources.get((repo, path))
        )
        def status(cap, field, index=0):
            return [r for r in results if r["capability"] == cap and r["field"] == field][index]["status"]
        self.assertEqual("drift", status("postmortem-drafting", "model"))
        self.assertEqual("ok", status("postmortem-drafting", "thinking"))
        self.assertEqual("recorded-gap", status("corpus-retrieval", "model", 0))
        self.assertEqual("gap-closed", status("corpus-retrieval", "model", 1))
        self.assertEqual("unreadable", status("watch-concierge", "model"))

    def test_main_offline_exits_zero(self):
        self.assertEqual(0, model_assignments.main([
            "--assignments", str(ROOT / "policy/model-assignments.json"),
            "--coverage", str(ROOT / "policy/model-promotion-coverage.json"),
        ]))


if __name__ == "__main__":
    unittest.main()
