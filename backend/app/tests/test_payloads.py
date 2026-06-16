import unittest
from app.core.payloads import resolve_payload, build_onboard_payload

class TestPayloadResolution(unittest.TestCase):
    def test_resolve_standard_onboard(self):
        step_config = {
            "type": "ONBOARD",
            "use_full_payload": False,
            "payload_overrides": {
                "lastName": "Doe"
            }
        }
        payload = resolve_payload(step_config, uid="12345")
        self.assertEqual(payload["partnerNumber"], "12345")
        self.assertEqual(payload["lastName"], "Doe")

    def test_resolve_full_payload_template(self):
        step_config = {
            "type": "PLAN_PURCHASE",
            "use_full_payload": True,
            "full_payload_template": {
                "custom_uid": "{{uid}}",
                "custom_contract": "{{contract_id}}",
                "tx": "{{tx_id}}",
                "time": "{{timestamp}}"
            }
        }
        payload = resolve_payload(step_config, uid="67890", contract_id="CON-999")
        self.assertEqual(payload["custom_uid"], "67890")
        self.assertEqual(payload["custom_contract"], "CON-999")
        self.assertTrue(len(payload["tx"]) > 0)
        self.assertTrue(len(payload["time"]) > 0)

if __name__ == "__main__":
    unittest.main()
