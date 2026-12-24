import copy
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ramone_route_registry as registry_module


class RamoneRouteRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry, self.schema, self.coverage = registry_module.load(ROOT)

    def route(self, data, route_id):
        return next(item for item in data["routes"] if item["id"] == route_id)

    def test_committed_registry_is_valid(self):
        self.assertEqual(registry_module.validate(ROOT), [])

    def test_banned_model_on_interactive_route_is_rejected(self):
        data = copy.deepcopy(self.registry)
        self.route(data, "openwebui-text-chat")["served_model"]["name"] = "llama3.1:8b"
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("serves banned model" in item for item in errors))

    def test_banned_model_is_allowed_on_non_interactive_summarisation(self):
        route = self.route(self.registry, "session-summarisation")
        self.assertEqual(route["served_model"]["name"], "llama3.1:8b")
        self.assertFalse(route["interactive"])
        self.assertEqual(registry_module.semantic_errors(self.registry, self.coverage), [])

    def test_voice_alias_is_not_the_served_model(self):
        route = self.route(self.registry, "hermes-voice-chat")
        self.assertEqual(route["served_model"]["advertised_alias"], "ramone-voice")
        self.assertEqual(route["served_model"]["name"], "qwen3.5-mtp")
        data = copy.deepcopy(self.registry)
        self.route(data, "hermes-voice-chat")["served_model"]["advertised_alias"] = "qwen3.5-mtp"
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("advertised_alias must differ" in item for item in errors))

    def test_promoted_route_needs_records_that_the_coverage_policy_knows(self):
        data = copy.deepcopy(self.registry)
        self.route(data, "public-estate-ask")["promotion_record_paths"] = []
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("needs promotion_record_paths" in item for item in errors))

        data = copy.deepcopy(self.registry)
        self.route(data, "public-estate-ask")["promotion_record_paths"] = [
            "promotions/records/ramone-rag-generation/invented.json"
        ]
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("is not in the coverage policy" in item for item in errors))

    def test_unpromoted_route_cannot_borrow_a_promotion_record(self):
        data = copy.deepcopy(self.registry)
        self.route(data, "watch-concierge")["promotion_record_paths"] = [
            "promotions/records/ramone-rag-generation/qwen3.5-mtp.json"
        ]
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("only a promoted route" in item for item in errors))

    def test_strong_deployment_evidence_needs_a_receipt(self):
        data = copy.deepcopy(self.registry)
        self.route(data, "public-estate-ask")["deployment_evidence"]["state"] = "live-verified"
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("needs a receipt_id" in item for item in errors))

    def test_no_route_claims_live_state_without_a_receipt(self):
        for route in self.registry["routes"]:
            self.assertNotIn(route["deployment_evidence"]["state"], {"live-verified", "owner-confirmed"}, route["id"])

    def test_public_routes_have_no_memory_and_no_private_loop(self):
        public = [item for item in self.registry["routes"] if item["scope"] == "public"]
        self.assertTrue(public)
        for route in public:
            self.assertEqual(route["memory_scope"], "none", route["id"])
            self.assertFalse(route["private_loop_reachable"], route["id"])
        data = copy.deepcopy(self.registry)
        self.route(data, "public-estate-ask")["private_loop_reachable"] = True
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("must not reach the private loop" in item for item in errors))

    def test_same_dimension_embedding_spaces_must_be_declared_distinct(self):
        data = copy.deepcopy(self.registry)
        for space in data["embedding_spaces"]:
            space["distinct_from"] = []
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("must be declared distinct" in item for item in errors))

    def test_unknown_capability_is_rejected(self):
        data = copy.deepcopy(self.registry)
        self.route(data, "watch-concierge")["capability"] = "not-a-capability"
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertTrue(any("not in the coverage policy" in item for item in errors))

    def test_routes_must_stay_sorted(self):
        data = copy.deepcopy(self.registry)
        data["routes"].reverse()
        errors = registry_module.semantic_errors(data, self.coverage)
        self.assertIn("routes must be sorted by id", errors)

    def test_schema_rejects_an_extra_field(self):
        data = copy.deepcopy(self.registry)
        data["routes"][0]["surprise"] = True
        errors = registry_module.base.validate_instance(data, self.schema)
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
