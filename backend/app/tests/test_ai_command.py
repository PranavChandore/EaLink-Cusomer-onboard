import unittest

from app.core.execution_engine import calculate_total_api_calls
from app.routers.ai_command import _rule_based_parse


class TestAICommandParser(unittest.TestCase):
    def test_wallet_topup_of_amount(self):
        from app.routers.ai_command import _rule_based_parse
        result = _rule_based_parse(
            "Onboard 300 customers in QAS and do wallet topup of 50000 then plan purchase and plan renew"
        )
        steps = result.workflow["workflow"]["steps"]
        topup = next(s for s in steps if s["type"] == "WALLET_TOPUP")
        self.assertEqual(topup["amount"], 50000)

    def test_renew_count_uses_customer_count_not_topup_amount(self):
        result = _rule_based_parse(
            "Create 10 customers, topup 500000, purchase plan for all "
            "then wait 30 seconds and renew."
        )
        workflow = result.workflow
        steps = workflow["workflow"]["steps"]

        self.assertEqual(workflow["customer_source"]["count"], 10)
        self.assertEqual(steps[1]["amount"], 500000)
        self.assertEqual(steps[3]["duration_seconds"], 30)

        renew_step = next(step for step in steps if step["type"] == "PLAN_RENEW")
        self.assertEqual(renew_step["count"], 10)

    def test_total_api_calls_respects_step_counts_and_waits(self):
        steps = [
            {"type": "ONBOARD", "count": 5},
            {"type": "WALLET_TOPUP", "count": 3},
            {"type": "WAIT", "duration_seconds": 30},
            {"type": "PLAN_RENEW", "count": 4},
        ]

        self.assertEqual(calculate_total_api_calls(steps, customer_count=10), 12)


if __name__ == "__main__":
    unittest.main()
