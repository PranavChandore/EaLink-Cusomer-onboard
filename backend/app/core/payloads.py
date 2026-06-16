"""
app/core/payloads.py
====================
Request payload builders for all operations.
All payloads use template variables resolved at runtime.
Users can override any field via payload_overrides.
"""
import json
import time
from typing import Any, Dict, Optional
from datetime import datetime


def _merge(base: dict, overrides: Optional[dict]) -> dict:
    """Deep-merge overrides into base payload."""
    if not overrides:
        return base
    result = base.copy()
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _merge(result[k], v)
        elif isinstance(v, list) and isinstance(result.get(k), list):
            # If both are lists of dicts, merge their first items
            if len(v) > 0 and len(result[k]) > 0 and isinstance(v[0], dict) and isinstance(result[k][0], dict):
                merged_item = _merge(result[k][0], v[0])
                result[k] = [merged_item] + result[k][1:]
            else:
                result[k] = v
        else:
            result[k] = v
    return result


def _ts() -> str:
    """Generate transaction timestamp in YYYYMMDDHHmmss format."""
    return datetime.utcnow().strftime("%Y%m%d%H%M%S")


def _tx_id() -> str:
    """Generate unique transaction ID (timestamp-based with random suffix to avoid bulk collisions)."""
    import random
    return f"{int(time.time() * 1000)}{random.randint(1000, 9999)}"


# ─── ONBOARD ──────────────────────────────────────────────────────────────────

def build_onboard_payload(uid: str, overrides: Optional[dict] = None) -> dict:
    base = {
        "firstName": f"USER{uid}",
        "streetAddress1": f"Street {uid}",
        "city": "BG",
        "region": "SOUTH",
        "country": "IQ",
        "mobile": [f"077{uid}"],
        "emailID": [f"user{uid}@gmail.com"],
        "BPKind": "Z003",
        "partnerNumber": uid,
        "ERPLegacyID": uid,
        "nationalIDNumber": uid,
        "salutation": "MR",
        "lastName": "",
        "district": "Baiji",
        "postalCode": 410300,
        "telephone": [f"077{uid}"],
        "distrChannel": 10,
        "LOB": [
            {
                "companyCode": 1000,
                "division": 10,
                "currency": "IQD",
                "advancePurchaseFlag": "A",
                "creditLimit": 1000,
                "invoicingCategory": 1,
                "payTerm": 5,
            }
        ],
    }
    return _merge(base, overrides)


# ─── WALLET TOPUP ─────────────────────────────────────────────────────────────

def build_topup_payload(uid: str, amount: float = 60_000, overrides: Optional[dict] = None) -> dict:
    base = {
        "bussinessPartnerID": uid,
        "amount": amount,
        "LOB": 10,
        "companyCode": "1000",
        "currency": "IQD",
        "paymentMode": "CASH",
        "transactionDetail": {
            "transactionID": _tx_id(),
            "transactionUser": "CM",
            "transactionTimestamp": "24012022192005",
        },
    }
    return _merge(base, overrides)


# ─── PLAN PURCHASE (operation=N) ──────────────────────────────────────────────

def build_plan_purchase_payload(
    uid: str,
    contract_id: str,
    transaction_user: str = "CM",
    plan_type: str = "FIBER 75",
    overrides: Optional[dict] = None,
    env_name: Optional[str] = None,
) -> dict:
    tx_id = _tx_id()
    tx_ts = _ts()
    
    # DEV planOperation duplicate checking is strict/buggy when client-provided transactionID is sent.
    # Omit transactionID and transactionTimestamp for DEV environment to let server auto-generate them.
    tx_detail = {"transactionUser": transaction_user}
    if env_name is None or env_name.upper() != "DEV":
        tx_detail["transactionID"] = tx_id
        tx_detail["transactionTimestamp"] = tx_ts

    base = {
        "planOperation": [
            {
                "commitPeriodUOM": "M",
                "aaaUsername": f"USER{uid}",
                "endUserId": uid,
                "operation": "N",
                "commitPeriodValue": 1,
                "items": [
                    {
                        "id": "BASE_PLAN",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "IPTV",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "PARENTAL_CONTROL",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                ],
                "quantity": 1,
                "purchaseType": "B",
                "salesType": "O",
                "serviceType": "PREPAID",
                "bundleCode": "FTTH_BASIC",
                "zoneId": "FDT26-RBG69",
                "newCustomer": True,
                "welcomeValidity": 0,
                "distributionChannel": "10",
                "salesOrg": 1000,
                "LOB": 10,
                "customerLifecycleStatus": "A",
                "transactionDetail": tx_detail,
                "aaaPassword": "1122",
                "PIN": None,
                "paymentMode": "EW",
                "paymentMethod": "W",
                "ccTransactionId": None,
                "validationAmount": 5000.0,
                "contractId": contract_id,
            }
        ],
        "transactionDetail": tx_detail,
    }
    return _merge(base, overrides)


# ─── PLAN RENEW (operation=R) ─────────────────────────────────────────────────

def build_plan_renew_payload(
    uid: str,
    contract_id: str,
    plan_type: str = "FIBER 150",
    overrides: Optional[dict] = None,
) -> dict:
    tx_id = _tx_id()
    tx_ts = _ts()
    base = {
        "planOperation": [
            {
                "operation": "R",
                "endUserId": uid,
                "aaaUsername": f"USER{uid}",
                "aaaPassword": "1122",
                "zoneId": "FDT26-RBG69",
                "paymentMode": "EW",
                "welcomeValidity": 0,
                "commitPeriodUOM": "M",
                "commitPeriodValue": "1",
                "serviceType": "PREPAID",
                "purchaseType": "B",
                "contractId": contract_id,
                "paymentMethod": "W",
                "PIN": "",
                "quantity": 1,
                "LOB": 10,
                "bundleCode": "FTTH_BASIC",
                "salesOrg": 1000,
                "validationAmount": 0,
                "distributionChannel": "10",
                "customerLifecycleStatus": "A",
                "transactionDetail": {
                    "transactionID": tx_id,
                    "transactionUser": "CM",
                    "transactionTimestamp": tx_ts,
                },
                "items": [
                    {
                        "id": "BASE_PLAN",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "IPTV",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "PARENTAL_CONTROL",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                ],
            }
        ],
        "transactionDetail": {
            "transactionID": tx_id,
            "transactionUser": "CM",
            "transactionTimestamp": tx_ts,
        },
    }
    return _merge(base, overrides)


# ─── PLAN CHANGE (operation=C) ────────────────────────────────────────────────

def build_plan_change_payload(
    uid: str,
    contract_id: str,
    plan_type: str = "FIBER 150",
    overrides: Optional[dict] = None,
) -> dict:
    tx_id = _tx_id()
    tx_ts = _ts()
    base = {
        "planOperation": [
            {
                "operation": "C",
                "endUserId": uid,
                "aaaUsername": f"USER{uid}",
                "aaaPassword": "1122",
                "zoneId": "FDT26-RBG69",
                "paymentMode": "EW",
                "welcomeValidity": 0,
                "commitPeriodUOM": "M",
                "commitPeriodValue": "1",
                "serviceType": "PREPAID",
                "purchaseType": "B",
                "contractId": contract_id,
                "paymentMethod": "W",
                "PIN": "",
                "quantity": 1,
                "LOB": 10,
                "bundleCode": "FTTH_BASIC",
                "salesOrg": 1000,
                "validationAmount": 0,
                "distributionChannel": "10",
                "customerLifecycleStatus": "A",
                "transactionDetail": {
                    "transactionID": tx_id,
                    "transactionUser": "CM",
                    "transactionTimestamp": tx_ts,
                },
                "items": [
                    {
                        "id": "BASE_PLAN",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "IPTV",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                    {
                        "id": "PARENTAL_CONTROL",
                        "characteristic": [{"name": "PLAN_TYPE", "value": [{"value": plan_type}]}],
                    },
                ],
            }
        ],
        "transactionDetail": {
            "transactionID": tx_id,
            "transactionUser": "CM",
            "transactionTimestamp": tx_ts,
        },
    }
    return _merge(base, overrides)


# ─── PLAN C-RENEW (operation=CR) ─────────────────────────────────────────────

def build_plan_c_renew_payload(
    uid: str,
    contract_id: str,
    plan_type: str = "FIBER 150",
    overrides: Optional[dict] = None,
) -> dict:
    base = build_plan_renew_payload(uid, contract_id, plan_type)
    # Change operation to CR
    base["planOperation"][0]["operation"] = "CR"
    return _merge(base, overrides)


# ─── REVERSAL ─────────────────────────────────────────────────────────────────

def build_reversal_payload(
    uid: str,
    contract_id: str,
    transaction_user: str = "CM",
    overrides: Optional[dict] = None,
) -> dict:
    tx_id = _tx_id()
    tx_ts = _ts()
    base = {
        "planOperation": [
            {
                "operation": "REV",
                "endUserId": uid,
                "aaaUsername": f"USER{uid}",
                "contractId": contract_id,
                "LOB": 10,
                "transactionDetail": {
                    "transactionID": tx_id,
                    "transactionUser": transaction_user,
                    "transactionTimestamp": tx_ts,
                },
            }
        ],
        "transactionDetail": {
            "transactionID": tx_id,
            "transactionUser": transaction_user,
            "transactionTimestamp": tx_ts,
        },
    }
    return _merge(base, overrides)


# ─── Payload Builder Router ───────────────────────────────────────────────────

OPERATION_BUILDERS = {
    "ONBOARD": build_onboard_payload,
    "TOPUP": build_topup_payload,
    "WALLET_TOPUP": build_topup_payload,
    "PLAN_PURCHASE": build_plan_purchase_payload,
    "PLAN_NEW": build_plan_purchase_payload,
    "PLAN_RENEW": build_plan_renew_payload,
    "PLAN_CHANGE": build_plan_change_payload,
    "PLAN_C_RENEW": build_plan_c_renew_payload,
    "REVERSAL": build_reversal_payload,
}


def resolve_payload(step_config: dict, uid: str, contract_id: Optional[str] = None, env_name: Optional[str] = None) -> dict:
    """Resolve payload for a step, supporting either standard dynamic template builder
    or a full payload template with variable replacement.
    """
    use_full = step_config.get("use_full_payload", False)
    full_template = step_config.get("full_payload_template")

    if use_full and full_template is not None:
        # If it's a dict/list, serialize it to JSON first
        if isinstance(full_template, (dict, list)):
            template_str = json.dumps(full_template)
        elif isinstance(full_template, str):
            template_str = full_template
        else:
            template_str = str(full_template)

        # Generate dynamic TX_ID and TIMESTAMP for replacement
        tx_id = _tx_id()
        timestamp = _ts()

        # Perform placeholder substitutions
        replacements = {
            "{{uid}}": uid,
            "{{UID}}": uid,
            "{{contract_id}}": contract_id or "",
            "{{CONTRACT_ID}}": contract_id or "",
            "{{tx_id}}": tx_id,
            "{{TX_ID}}": tx_id,
            "{{timestamp}}": timestamp,
            "{{TIMESTAMP}}": timestamp,
        }

        for placeholder, replacement in replacements.items():
            template_str = template_str.replace(placeholder, replacement)

        try:
            return json.loads(template_str)
        except Exception as e:
            raise ValueError(f"Invalid resolved JSON payload: {e}")

    # Otherwise, fall back to default builders based on operation type
    step_type = step_config.get("type", "").upper()
    overrides = step_config.get("payload_overrides") or {}

    if step_type == "ONBOARD":
        return build_onboard_payload(uid, overrides)
    elif step_type in ("WALLET_TOPUP", "TOPUP"):
        amount = step_config.get("amount", 60_000)
        return build_topup_payload(uid, amount, overrides)
    elif step_type == "PLAN_PURCHASE":
        plan_type = step_config.get("plan_type", "FIBER 75")
        tx_user = step_config.get("transaction_user", "CM")
        return build_plan_purchase_payload(uid, contract_id or "", tx_user, plan_type, overrides, env_name=env_name)
    elif step_type == "PLAN_RENEW":
        plan_type = step_config.get("plan_type", "FIBER 150")
        return build_plan_renew_payload(uid, contract_id or "", plan_type, overrides)
    elif step_type == "PLAN_CHANGE":
        plan_type = step_config.get("plan_type", "FIBER 150")
        return build_plan_change_payload(uid, contract_id or "", plan_type, overrides)
    elif step_type == "PLAN_C_RENEW":
        plan_type = step_config.get("plan_type", "FIBER 150")
        return build_plan_c_renew_payload(uid, contract_id or "", plan_type, overrides)
    elif step_type == "REVERSAL":
        tx_user = step_config.get("transaction_user", "CM")
        return build_reversal_payload(uid, contract_id or "", tx_user, overrides)
    else:
        return overrides

