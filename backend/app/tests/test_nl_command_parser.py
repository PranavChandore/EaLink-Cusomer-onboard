"""Tests for natural-language command parser."""

import unittest

from app.core.nl_command_parser import parse_natural_language, parse_command_intent
from app.routers.ai_command import _rule_based_parse


class TestNLCommandParser(unittest.TestCase):
    def test_marathi_mixed_command(self):
        text = (
            "bhai aj QAS madhe 300 plan purchase pahije ani 300 renew kara "
            "topu p amount should be 500"
        )
        intent = parse_command_intent(text)
        self.assertEqual(intent.environment, "QAS")
        self.assertEqual(intent.default_count, 300)
        self.assertEqual(intent.topup_amount, 500)

        workflow, _ = parse_natural_language(text)
        steps = workflow["workflow"]["steps"]
        types = [s["type"] for s in steps]
        self.assertIn("PLAN_PURCHASE", types)
        self.assertIn("PLAN_RENEW", types)
        self.assertIn("WALLET_TOPUP", types)

        purchase = next(s for s in steps if s["type"] == "PLAN_PURCHASE")
        renew = next(s for s in steps if s["type"] == "PLAN_RENEW")
        topup = next(s for s in steps if s["type"] == "WALLET_TOPUP")
        self.assertEqual(purchase["count"], 300)
        self.assertEqual(renew["count"], 300)
        self.assertEqual(topup["amount"], 500)

    def test_per_step_different_counts(self):
        text = "Onboard 100 customers, purchase plan for 80, renew 50 customers"
        intent = parse_command_intent(text)
        workflow, _ = parse_natural_language(text)
        steps = {s["type"]: s for s in workflow["workflow"]["steps"]}
        self.assertEqual(steps["ONBOARD"]["count"], 100)
        self.assertEqual(steps["PLAN_PURCHASE"]["count"], 80)
        self.assertEqual(steps["PLAN_RENEW"]["count"], 50)

    def test_amount_should_be(self):
        workflow, _ = parse_natural_language(
            "create 20 customers topup amount should be 75000 then purchase and renew"
        )
        topup = next(s for s in workflow["workflow"]["steps"] if s["type"] == "WALLET_TOPUP")
        self.assertEqual(topup["amount"], 75000)

    def test_amount_cash_is(self):
        workflow, _ = parse_natural_language(
            "Onboard 10 customers in QAS, wallet topup amount cash is 1000 then purchase"
        )
        topup = next(s for s in workflow["workflow"]["steps"] if s["type"] == "WALLET_TOPUP")
        self.assertEqual(topup["amount"], 1000)
        self.assertEqual(topup["payload_overrides"]["paymentMode"], "CASH")

    def test_wallet_amount_plain(self):
        workflow, _ = parse_natural_language(
            "create 5 customers wallet amount 25000 and plan purchase"
        )
        topup = next(s for s in workflow["workflow"]["steps"] if s["type"] == "WALLET_TOPUP")
        self.assertEqual(topup["amount"], 25000)

    def test_cash_topup_amount(self):
        intent = parse_command_intent("topup cash 5000 for 20 customers")
        self.assertEqual(intent.topup_amount, 5000)
        self.assertEqual(intent.payment_mode, "CASH")

    def test_commitment_period(self):
        workflow, _ = parse_natural_language(
            "Onboard 10 customers in QAS, purchase plan with commitment period 12 then renew"
        )
        purchase = next(s for s in workflow["workflow"]["steps"] if s["type"] == "PLAN_PURCHASE")
        renew = next(s for s in workflow["workflow"]["steps"] if s["type"] == "PLAN_RENEW")
        self.assertEqual(
            purchase["payload_overrides"]["planOperation"][0]["commitPeriodValue"], 12
        )
        self.assertEqual(
            renew["payload_overrides"]["planOperation"][0]["commitPeriodUOM"], "M"
        )

    def test_rule_based_backward_compat(self):
        result = _rule_based_parse(
            "Onboard 300 customers in QAS and do wallet topup of 50000 then plan purchase and plan renew"
        )
        topup = next(s for s in result.workflow["workflow"]["steps"] if s["type"] == "WALLET_TOPUP")
        self.assertEqual(topup["amount"], 50000)
        self.assertEqual(result.workflow["customer_source"]["count"], 300)


if __name__ == "__main__":
    unittest.main()
