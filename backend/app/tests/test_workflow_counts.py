"""Tests for customer pool vs per-step count resolution."""

import unittest

from app.core.workflow_counts import normalize_workflow, resolve_customer_pool_count
from app.core.nl_command_parser import parse_natural_language, parse_command_intent


class TestWorkflowCounts(unittest.TestCase):
    def test_new_onboard_sets_pool(self):
        wf = normalize_workflow({
            "customer_source": {"source": "new", "count": 1},
            "workflow": {"steps": [
                {"type": "ONBOARD", "count": 300},
                {"type": "WALLET_TOPUP", "count": 300},
                {"type": "PLAN_PURCHASE", "count": 200},
                {"type": "PLAN_RENEW", "count": 50},
            ]},
        })
        self.assertEqual(wf["customer_source"]["count"], 300)
        self.assertTrue(wf["count_summary"]["has_per_step_limits"])

    def test_existing_uses_max_step(self):
        pool = resolve_customer_pool_count("existing", [
            {"type": "PLAN_PURCHASE", "count": 300},
            {"type": "PLAN_RENEW", "count": 200},
        ])
        self.assertEqual(pool, 300)

    def test_per_step_counts_preserved(self):
        wf, _ = parse_natural_language(
            "Onboard 100 customers, purchase plan for 80, renew 50 customers"
        )
        self.assertEqual(wf["customer_source"]["count"], 100)
        steps = {s["type"]: s["count"] for s in wf["workflow"]["steps"]}
        self.assertEqual(steps["ONBOARD"], 100)
        self.assertEqual(steps["PLAN_PURCHASE"], 80)
        self.assertEqual(steps["PLAN_RENEW"], 50)

    def test_existing_customers_no_false_onboard(self):
        intent = parse_command_intent(
            "Use existing 300 customers and renew plan for 200"
        )
        self.assertEqual(intent.source, "existing")
        types = [s.type for s in intent.steps]
        self.assertNotIn("ONBOARD", types)
        wf, _ = parse_natural_language(
            "Use existing 300 customers and renew plan for 200"
        )
        self.assertEqual(wf["customer_source"]["source"], "existing")
        # Pool 300 from text; renew step limited to 200
        self.assertEqual(wf["customer_source"]["count"], 300)
        renew = next(s for s in wf["workflow"]["steps"] if s["type"] == "PLAN_RENEW")
        self.assertEqual(renew["count"], 200)

    def test_for_all_applies_pool(self):
        wf, _ = parse_natural_language(
            "Create 50 customers, topup and purchase plan for all then renew"
        )
        steps = {s["type"]: s["count"] for s in wf["workflow"]["steps"] if s["type"] != "WAIT"}
        self.assertEqual(wf["customer_source"]["count"], 50)
        self.assertEqual(steps["WALLET_TOPUP"], 50)
        self.assertEqual(steps["PLAN_PURCHASE"], 50)
        self.assertEqual(steps["PLAN_RENEW"], 50)


if __name__ == "__main__":
    unittest.main()
