"""
Natural-language command parser — human-friendly, multilingual (EN + Hinglish/Marathi).

Extracts environment, customer source, per-step counts, topup amount, and wait duration
from free-form text without requiring rigid grammar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

DEFAULT_TOPUP_AMOUNT = 60_000
DEFAULT_WAIT_SECONDS = 300
DEFAULT_COUNT = 10
PLAN_STEP_TYPES = ("PLAN_PURCHASE", "PLAN_RENEW", "PLAN_CHANGE", "PLAN_C_RENEW")

# Captures numbers like 300, 50,000 — not lone commas
_NUM = r"(\d[\d,_]*)"


def _parse_int(value: str) -> int:
    return int(value.replace(",", "").replace("_", ""))


# ─── Keyword maps (English + common Hinglish/Marathi) ───────────────────────

ONBOARD_HINTS = (
    "onboard", "on board", "create", "new customer", "new customers",
    "banav", "banva", "navin", "customers create",
)
TOPUP_HINTS = (
    "topup", "top up", "top-up", "wallet", "topu", "top u", "recharge", "balance",
)
PURCHASE_HINTS = (
    "plan purchase", "purchase plan", "purchase", "new plan", "plan new",
    "plan pahije", "pahije", "plan buy", "buy plan",
)
RENEW_HINTS = (
    "plan renew", "renew plan", "renewal", "renew kara", "kara renew", "renew",
)
CHANGE_HINTS = ("plan change", "change plan", "change")
REVERSAL_HINTS = ("reversal", "reverse", "undo")
EXISTING_HINTS = (
    "existing", "previous", "already created", "use customer", "old customer",
    "existing customer", "already onboarded",
)
WAIT_HINTS = ("wait", "pause", "delay", "thamba", "wait kara")


@dataclass
class StepIntent:
    type: str
    count: Optional[int] = None
    amount: Optional[int] = None
    duration_seconds: Optional[int] = None


@dataclass
class CommandIntent:
    environment: str = "QAS"
    source: str = "new"  # new | existing
    default_count: int = DEFAULT_COUNT
    topup_amount: Optional[int] = None
    payment_mode: Optional[str] = None  # CASH | EW | CC for WALLET_TOPUP
    wait_seconds: int = DEFAULT_WAIT_SECONDS
    commitment_period: Optional[int] = None  # months (commitPeriodValue)
    steps: list[StepIntent] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _has_any(text: str, hints: tuple[str, ...]) -> bool:
    return any(h in text for h in hints)


def _extract_environment(text: str) -> str:
    t = text.lower()
    if re.search(r'\bprod\b|production', t):
        return "PROD"
    if re.search(r'\bdev\b|development', t):
        return "DEV"
    if re.search(r'\bqas\b', t):
        return "QAS"
    return "QAS"


def _extract_topup_amount(text: str) -> Optional[int]:
    """Extract wallet top-up amount from many phrasings (EN / Hinglish)."""
    t = text.lower()
    # More specific patterns first (cash + amount combos, wallet amount, etc.)
    patterns = [
        r'amount\s+cash\s+is\s+([\d,_]+)',
        r'amount\s+(?:in\s+)?cash\s+(?:is\s+)?([\d,_]+)',
        r'cash\s+amount\s+(?:is\s+)?([\d,_]+)',
        r'amount\s+([\d,_]+)\s+cash\b',
        r'(?:topup|top\s*up|wallet)\s+(?:with\s+)?cash\s+(?:of\s+)?([\d,_]+)',
        r'cash\s+(?:topup|top\s*up|wallet)\s+(?:of\s+|amount\s+)?([\d,_]+)',
        r'wallet\s+amount\s+(?:should\s+be|is|of|=|:)?\s*([\d,_]+)',
        r'(?:topu?\s*p?|wallet)\s*amount\s+(?:should\s+be|is|of|=|:)?\s*([\d,_]+)',
        r'amount\s+(?:should\s+be|is|of|=|:)\s*([\d,_]+)',
        r'(?:wallet\s+)?(?:top\s*up|topup)\s+(?:of|for|amount|with)\s+([\d,_]+)',
        r'(?:top\s*up|topup)\s+(?:of|for)\s+([\d,_]+)',
        r'(?:top\s*up|topup)\s+(\d[\d,_]*)\s*(?:iqd)?',
        r'([\d,_]+)\s*iqd\s+(?:top\s*up|topup|wallet)',
        r'\b(?:top\s*up|topup|wallet)\s+(?:amount\s+)?(\d[\d,_]*)\b',
        r'\b(\d[\d,_]*)\s+(?:for\s+)?(?:wallet\s+)?(?:top\s*up|topup)\b',
    ]
    for pattern in patterns:
        m = re.search(pattern, t)
        if m:
            val = m.group(1)
            # Guard: skip if the captured group doesn't start with a digit
            if not val or not val[0].isdigit():
                continue
            return _parse_int(val)
    return None


def _extract_payment_mode(text: str) -> Optional[str]:
    """Extract wallet payment mode when user mentions cash / EW / card."""
    t = text.lower()
    # Explicit payment-mode phrases
    explicit = [
        (r'\b(?:payment\s*mode|pay(?:ment)?\s+(?:by|via|with)|mode)\s+(?:is\s+)?cash\b', "CASH"),
        (r'\b(?:payment\s*mode|pay(?:ment)?\s+(?:by|via|with)|mode)\s+(?:is\s+)?ew\b', "EW"),
        (r'\b(?:payment\s*mode|pay(?:ment)?\s+(?:by|via|with)|mode)\s+(?:is\s+)?(?:cc|credit\s*card)\b', "CC"),
    ]
    for pattern, mode in explicit:
        if re.search(pattern, t):
            return mode

    # Amount + cash phrasing implies CASH top-up
    if re.search(
        r'\b(?:amount\s+cash|cash\s+amount|amount\s+\d+\s+cash|cash\s+(?:topup|top\s*up|wallet))\b', t
    ):
        return "CASH"

    # cash near wallet/topup context (not IQD currency noise)
    if re.search(r'\b(?:topup|top\s*up|wallet)\b.{0,25}\bcash\b', t):
        return "CASH"
    if re.search(r'\bcash\b.{0,25}\b(?:topup|top\s*up|wallet)\b', t):
        return "CASH"

    if re.search(r'\b(?:topup|top\s*up|wallet)\b.{0,25}\bew\b', t):
        return "EW"
    if re.search(r'\b(?:credit\s*card|cc)\b.{0,25}\b(?:topup|top\s*up|wallet)\b', t):
        return "CC"

    return None


def _extract_commitment_period(text: str) -> Optional[int]:
    """Extract commitment period in months from natural language."""
    t = text.lower()
    patterns = [
        r'commit(?:ment)?\s+period\s+(?:to\s+)?(\d+)',
        r'change\s+commit(?:ment)?\s+period\s+to\s+(\d+)',
        r'period\s+(?:to\s+)?(\d+)\s*(?:months?|m\b)',
        r'(\d+)\s+month\s+commit(?:ment)?',
        r'commit(?:ment)?\s+(\d+)\s+months?',
    ]
    for pattern in patterns:
        m = re.search(pattern, t)
        if m:
            return _parse_int(m.group(1))
    return None


def _extract_wait_seconds(text: str) -> int:
    t = text.lower()
    m = re.search(r'\bwait\s+([\d,_]+)\s*(seconds?|secs?|minutes?|mins?)?\b', t)
    if m:
        val = _parse_int(m.group(1))
        unit = m.group(2) or "seconds"
        return val * 60 if unit and unit.startswith(("minute", "min")) else val
    m = re.search(r'\b([\d,_]+)\s*(minutes?|mins?)\s+wait\b', t)
    if m:
        return _parse_int(m.group(1)) * 60
    return DEFAULT_WAIT_SECONDS


def _first_number(patterns: list[str], text: str) -> Optional[int]:
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m and m.lastindex and m.group(1) and m.group(1).strip():
            return _parse_int(m.group(1))
    return None


# Per-step count patterns — number before OR after operation phrase
_STEP_COUNT_PATTERNS: dict[str, list[str]] = {
    "ONBOARD": [
        rf'\bonboard\s+{_NUM}',
        rf'\bcreate\s+{_NUM}\s+customers?',
        rf'{_NUM}\s+customers?\s+(?:onboard|create)',
        rf'{_NUM}\s+customers?\b',
    ],
    "WALLET_TOPUP": [
        rf'\btop\s*up\s+{_NUM}\s+customers?',
    ],
    "PLAN_PURCHASE": [
        rf'{_NUM}\s+plan\s*purchase',
        rf'\bplan\s*purchase\s+(?:for\s+)?{_NUM}',
        rf'\bpurchase\s+plan\s+for\s+{_NUM}',
        rf'\bpurchase\s+(?:plan\s+)?for\s+{_NUM}',
        rf'{_NUM}\s+plan\s+pahije',
        rf'plan\s+pahije\s+(?:for\s+)?{_NUM}',
    ],
    "PLAN_RENEW": [
        rf'{_NUM}\s+plan\s*renew',
        rf'\brenew\s+{_NUM}\s+customers?',
        rf'{_NUM}\s+renew',
        rf'\brenew\s+(?:plan\s+)?(?:for\s+)?{_NUM}',
        rf'{_NUM}\s+renew\s+kara',
        rf'renew\s+kara\s+(?:for\s+)?{_NUM}',
    ],
    "PLAN_CHANGE": [
        rf'{_NUM}\s+plan\s*change',
        rf'\bplan\s*change\s+(?:for\s+)?{_NUM}',
    ],
    "REVERSAL": [
        rf'{_NUM}\s+reversal',
        rf'\breversal\s+(?:for\s+)?{_NUM}',
    ],
}


def _extract_step_count(text: str, step_type: str) -> Optional[int]:
    return _first_number(_STEP_COUNT_PATTERNS.get(step_type, []), text)


# Step-type keywords for "for all" proximity matching
_STEP_KEYWORDS: dict[str, tuple[str, ...]] = {
    "ONBOARD": ("onboard", "create", "new customer"),
    "WALLET_TOPUP": ("topup", "top up", "top-up", "wallet"),
    "PLAN_PURCHASE": ("purchase", "pahije", "buy plan"),
    "PLAN_RENEW": ("renew", "renewal", "renew kara"),
    "PLAN_CHANGE": ("change plan", "plan change"),
    "REVERSAL": ("reversal", "reverse"),
}


def _pool_anchor(steps: list[StepIntent], intent: CommandIntent, step_counts: dict[str, int]) -> int:
    onboard = next((s for s in steps if s.type == "ONBOARD"), None)
    if onboard and onboard.count:
        return onboard.count
    if step_counts:
        return max(step_counts.values())
    return intent.default_count


def _has_global_forall(text: str) -> bool:
    t = text.lower()
    return bool(re.search(
        r'\b(?:for\s+all|all\s+of\s+them|everyone|each\s+customer|sab(?:hi)?|sarva)\b', t
    )) or bool(re.search(r'\bfor\s+all\s+customers?\b', t))


def _step_has_forall(text: str, step_type: str) -> bool:
    """True if text says 'for all' near this step's keywords."""
    t = text.lower()
    if not re.search(r'\b(?:for\s+all|all\s+customers?)\b', t):
        return False
    keywords = _STEP_KEYWORDS.get(step_type, ())
    for kw in keywords:
        if kw in t:
            return True
    return False


def _apply_forall_counts(
    text: str,
    steps: list[StepIntent],
    intent: CommandIntent,
    step_counts: dict[str, int],
) -> None:
    """When user says 'for all', copy pool anchor onto steps without explicit counts."""
    if not _has_global_forall(text) and not any(_step_has_forall(text, s.type) for s in steps):
        return
    anchor = _pool_anchor(steps, intent, step_counts)
    applied: list[str] = []
    for step in steps:
        if step.type == "WAIT":
            continue
        if step.type in step_counts:
            continue
        if _has_global_forall(text) or _step_has_forall(text, step.type):
            step.count = anchor
            applied.append(step.type)
    if applied:
        intent.notes.append(
            f"Pool size {anchor} applied to {', '.join(applied)} (for all / all customers)"
        )


def _infer_default_count(text: str, step_counts: dict[str, int]) -> int:
    if step_counts:
        return max(step_counts.values())
    m = re.search(rf'\b{_NUM}\s+customers?\b', text, re.I)
    if m:
        return _parse_int(m.group(1))
    # Largest standalone number not clearly an amount (< 100000) or wait duration
    amounts = {_extract_topup_amount(text)}
    wait = _extract_wait_seconds(text)
    candidates = []
    for m in re.finditer(rf'\b{_NUM}\b', text):
        n = _parse_int(m.group(1))
        if n in amounts or n == wait:
            continue
        if n < 100_000:  # likely a count, not IQD amount
            candidates.append(n)
    return max(candidates) if candidates else DEFAULT_COUNT


def parse_command_intent(text: str) -> CommandIntent:
    """Parse free-form human command into structured intent."""
    t = text.lower()
    intent = CommandIntent(environment=_extract_environment(text))
    intent.topup_amount = _extract_topup_amount(text)
    intent.payment_mode = _extract_payment_mode(text)
    intent.wait_seconds = _extract_wait_seconds(text)
    if intent.payment_mode:
        intent.notes.append(f"Wallet payment mode set to {intent.payment_mode}")
    intent.commitment_period = _extract_commitment_period(text)
    if intent.commitment_period:
        intent.notes.append(
            f"Commitment period set to {intent.commitment_period} months on plan steps"
        )

    # Bare "N customers" alone does not mean onboard (e.g. "300 existing customers renew")
    wants_onboard = (
        _has_any(t, ONBOARD_HINTS)
        or bool(re.search(r'\b(?:create|onboard|new)\b.{0,40}\d+\s+customers?\b', t))
        or bool(re.search(r'\b\d+\s+customers?\s+(?:to\s+)?(?:onboard|create)\b', t))
    )
    wants_topup = _has_any(t, TOPUP_HINTS) or intent.topup_amount is not None
    wants_purchase = _has_any(t, PURCHASE_HINTS)
    wants_renew = _has_any(t, RENEW_HINTS)
    wants_change = _has_any(t, CHANGE_HINTS)
    wants_reversal = _has_any(t, REVERSAL_HINTS)
    wants_wait = _has_any(t, WAIT_HINTS)
    wants_existing = _has_any(t, EXISTING_HINTS)

    # Per-step counts from text
    step_counts: dict[str, int] = {}
    for stype in _STEP_COUNT_PATTERNS:
        c = _extract_step_count(text, stype)
        if c is not None:
            step_counts[stype] = c

    intent.default_count = _infer_default_count(text, step_counts)

    # Source: existing if user says so, or only post-onboard ops without create/onboard
    if wants_existing:
        intent.source = "existing"
    elif not wants_onboard and (wants_purchase or wants_renew or wants_change) and not re.search(
        r'\bcreate\b|\bonboard\b|\bnew\s+customers?\b', t
    ):
        intent.source = "existing"
        intent.notes.append("No onboard/create mentioned — using existing customers")
    else:
        intent.source = "new"

    def _count_for(stype: str) -> int:
        return step_counts.get(stype, intent.default_count)

    steps: list[StepIntent] = []

    if intent.source == "new" or wants_onboard:
        steps.append(StepIntent("ONBOARD", count=_count_for("ONBOARD")))

    if intent.source == "new" or wants_topup:
        amount = intent.topup_amount if intent.topup_amount is not None else DEFAULT_TOPUP_AMOUNT
        steps.append(StepIntent(
            "WALLET_TOPUP",
            count=_count_for("WALLET_TOPUP"),
            amount=amount,
        ))

    if wants_purchase:
        steps.append(StepIntent("PLAN_PURCHASE", count=_count_for("PLAN_PURCHASE")))
        steps.append(StepIntent("WAIT", duration_seconds=intent.wait_seconds))
    elif wants_wait and not wants_purchase:
        steps.append(StepIntent("WAIT", duration_seconds=intent.wait_seconds))

    if wants_renew:
        steps.append(StepIntent("PLAN_RENEW", count=_count_for("PLAN_RENEW")))

    if wants_change:
        steps.append(StepIntent("PLAN_CHANGE", count=_count_for("PLAN_CHANGE")))

    if wants_reversal:
        steps.append(StepIntent("REVERSAL", count=_count_for("REVERSAL")))

    # Default full workflow if nothing detected
    if not steps:
        amount = intent.topup_amount if intent.topup_amount is not None else DEFAULT_TOPUP_AMOUNT
        steps = [
            StepIntent("ONBOARD", count=intent.default_count),
            StepIntent("WALLET_TOPUP", count=intent.default_count, amount=amount),
            StepIntent("PLAN_PURCHASE", count=intent.default_count),
            StepIntent("WAIT", duration_seconds=intent.wait_seconds),
            StepIntent("PLAN_RENEW", count=intent.default_count),
        ]
        intent.notes.append("No specific operations detected — using full default workflow")

    _apply_forall_counts(text, steps, intent, step_counts)
    intent.steps = steps
    return intent


def intent_to_workflow(intent: CommandIntent) -> dict:
    """Convert CommandIntent to API workflow JSON."""
    from app.core.workflow_counts import normalize_workflow

    steps_json = []
    for i, step in enumerate(intent.steps, 1):
        entry: dict = {"id": f"step{i}", "type": step.type}
        if step.type == "WAIT":
            entry["duration_seconds"] = step.duration_seconds or DEFAULT_WAIT_SECONDS
            entry["count"] = 0
        else:
            entry["count"] = step.count if step.count is not None else intent.default_count
        if step.type == "WALLET_TOPUP":
            entry["amount"] = step.amount if step.amount is not None else (
                intent.topup_amount or DEFAULT_TOPUP_AMOUNT
            )
            if intent.payment_mode:
                entry["payload_overrides"] = {
                    **entry.get("payload_overrides", {}),
                    "paymentMode": intent.payment_mode,
                }
        if step.type in PLAN_STEP_TYPES and intent.commitment_period:
            entry["payload_overrides"] = {
                "planOperation": [{
                    "commitPeriodValue": intent.commitment_period,
                    "commitPeriodUOM": "M",
                }],
            }
        steps_json.append(entry)

    raw = {
        "environment": intent.environment,
        "customer_source": {"source": intent.source, "count": intent.default_count},
        "workflow": {"steps": steps_json},
        "concurrency": 50,
    }
    return normalize_workflow(raw, fallback_count=intent.default_count)


def build_explanation(text: str, intent: CommandIntent, workflow: dict) -> str:
    steps = workflow.get("workflow", {}).get("steps", [])
    labels = []
    for s in steps:
        if s["type"] == "WAIT":
            labels.append(f"WAIT({s.get('duration_seconds', 300)}s)")
        elif s["type"] == "WALLET_TOPUP":
            mode = (s.get("payload_overrides") or {}).get("paymentMode", "")
            mode_str = f", {mode}" if mode else ""
            labels.append(f"WALLET_TOPUP({s.get('count')}×{s.get('amount', 0):,} IQD{mode_str})")
        else:
            labels.append(f"{s['type']}({s.get('count', '?')})")

    topup = intent.topup_amount
    topup_str = f"{topup:,} IQD" if topup else "default"
    note = f" | {'; '.join(intent.notes)}" if intent.notes else ""
    return (
        f"Parsed '{text[:55]}...' → {' → '.join(labels)} in {intent.environment} "
        f"({intent.source} customers, base count {intent.default_count}, topup {topup_str}){note}"
    )


def parse_natural_language(text: str) -> tuple[dict, str]:
    """Main entry: text → (workflow dict, explanation)."""
    intent = parse_command_intent(text)
    workflow = intent_to_workflow(intent)
    explanation = build_explanation(text, intent, workflow)
    workflow["explanation"] = explanation
    workflow["warnings"] = list(intent.notes)
    suggestions: list[str] = []
    has_plan = any(s.type in PLAN_STEP_TYPES for s in intent.steps)
    if has_plan and not intent.commitment_period:
        suggestions.append(
            "Plan steps use the default commitment period (6 months). "
            "Say e.g. 'commitment period 12' to change it."
        )
    summary = workflow.get("count_summary") or {}
    if summary.get("has_per_step_limits"):
        suggestions.append(summary.get("reason", ""))
    workflow["suggestions"] = suggestions
    return workflow, explanation
