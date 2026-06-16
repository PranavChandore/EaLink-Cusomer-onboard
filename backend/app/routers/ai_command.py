"""
app/routers/ai_command.py
=========================
AI-powered command parsing: converts natural language to workflow JSON.
Uses free NL parser by default; optional Gemini when user opts in and API key is set.
"""

import json
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.core.nl_command_parser import parse_natural_language, parse_command_intent, intent_to_workflow
from app.core.workflow_counts import normalize_workflow

router = APIRouter(prefix="/api/ai", tags=["AI Command"])


SYSTEM_PROMPT = """You are a workflow parser for the EarthLink Automation Platform.
Users write in English, Hinglish, or Marathi — understand all freely.

Supported operations: ONBOARD, WALLET_TOPUP, PLAN_PURCHASE, PLAN_RENEW, PLAN_CHANGE, PLAN_C_RENEW, REVERSAL, WAIT

Rules:
1. Extract EXACT numbers from user text — per step if given (e.g. "300 purchase and 200 renew" → different counts)
2. WALLET_TOPUP amount = user's stated amount exactly ("amount should be 500" → 500, NOT 60000)
3. Use 60000 topup only if no amount mentioned
4. Marathi/Hinglish: "pahije"=purchase, "kara"=do/renew, "madhe"=in environment
5. If user only says purchase+renew without onboard/create → customer_source.source = "existing"
6. If user says onboard/create/new customers → source = "new" and include ONBOARD + WALLET_TOPUP
7. After PLAN_PURCHASE add WAIT (default 300s or user minutes/seconds)
8. Default environment QAS unless DEV/PROD mentioned
9. commitment period in months → payload_overrides.planOperation[0].commitPeriodValue + commitPeriodUOM "M"

Respond ONLY with valid JSON:
{
  "environment": "QAS",
  "customer_source": {"source": "new", "count": 300},
  "workflow": {
    "steps": [
      {"id": "step1", "type": "ONBOARD", "count": 300},
      {"id": "step2", "type": "WALLET_TOPUP", "count": 300, "amount": 500},
      {"id": "step3", "type": "PLAN_PURCHASE", "count": 300},
      {"id": "step4", "type": "WAIT", "duration_seconds": 300},
      {"id": "step5", "type": "PLAN_RENEW", "count": 300}
    ]
  },
  "concurrency": 50,
  "explanation": "Brief explanation listing each step count and topup amount"
}
"""


class AICommandRequest(BaseModel):
    text: str
    language_hint: str | None = None
    use_gemini: bool = False  # opt-in — NL parser is free; Gemini uses API credits


class AICommandResponse(BaseModel):
    workflow: dict
    explanation: str
    raw_input: str
    warnings: list[str] = []
    suggestions: list[str] = []
    parser_mode: str = "nl"  # nl | gemini


def _response_from_nl(text: str) -> AICommandResponse:
    workflow, explanation = parse_natural_language(text)
    warnings = workflow.pop("warnings", [])
    suggestions = workflow.pop("suggestions", [])
    return AICommandResponse(
        workflow=workflow,
        explanation=explanation,
        raw_input=text,
        warnings=warnings,
        suggestions=suggestions,
        parser_mode="nl",
    )


def _merge_workflow(ai_workflow: dict, nl_workflow: dict, user_text: str) -> dict:
    """
    Prefer NL parser for counts/amounts (deterministic); keep AI step structure if richer.
    NL parser wins on numeric fields extracted from original user text.
    """
    intent = parse_command_intent(user_text)
    nl = intent_to_workflow(intent)

    merged = {**ai_workflow}
    merged["environment"] = nl.get("environment") or ai_workflow.get("environment", "QAS")

    merged["customer_source"] = {
        **(ai_workflow.get("customer_source") or {}),
        **(nl.get("customer_source") or {}),
    }

    ai_steps = (ai_workflow.get("workflow") or {}).get("steps") or []
    nl_steps = (nl.get("workflow") or {}).get("steps") or []

    if len(nl_steps) >= len(ai_steps) or intent.topup_amount is not None:
        final_steps = nl_steps
    else:
        final_steps = []
        for i, ai_step in enumerate(ai_steps):
            nl_step = nl_steps[i] if i < len(nl_steps) else {}
            step = {**ai_step, **nl_step}
            if nl_step.get("count") is not None:
                step["count"] = nl_step["count"]
            if nl_step.get("amount") is not None:
                step["amount"] = nl_step["amount"]
            if nl_step.get("duration_seconds") is not None:
                step["duration_seconds"] = nl_step["duration_seconds"]
            if nl_step.get("payload_overrides"):
                step["payload_overrides"] = nl_step["payload_overrides"]
            final_steps.append(step)

    merged["workflow"] = {"steps": final_steps}
    merged["concurrency"] = ai_workflow.get("concurrency") or 50
    return normalize_workflow(merged)


@router.post("/parse-command", response_model=AICommandResponse)
async def parse_command(body: AICommandRequest):
    from app.config import settings

    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Command text is required")

    nl_resp = _response_from_nl(text)

    if not body.use_gemini:
        return nl_resp

    if not settings.GEMINI_API_KEY:
        nl_resp.warnings = [
            *nl_resp.warnings,
            "Gemini requested but GEMINI_API_KEY is not configured — used free NL parser instead.",
        ]
        return nl_resp

    try:
        import httpx
        prompt = f"{SYSTEM_PROMPT}\n\nUser input: {text}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={settings.GEMINI_API_KEY}",
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.15, "maxOutputTokens": 1536},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            raw = data["candidates"][0]["content"]["parts"][0]["text"]

        json_match = re.search(r'\{[\s\S]+\}', raw)
        if not json_match:
            raise ValueError("No JSON in AI response")

        ai_parsed = json.loads(json_match.group())
        merged = _merge_workflow(ai_parsed, nl_resp.workflow, text)
        explanation = merged.get("explanation") or nl_resp.explanation

        return AICommandResponse(
            workflow=merged,
            explanation=explanation,
            raw_input=text,
            warnings=nl_resp.warnings,
            suggestions=nl_resp.suggestions,
            parser_mode="gemini",
        )

    except Exception as e:
        logger.warning(f"[AI] Gemini failed: {e}, using NL parser")
        nl_resp.warnings = [*nl_resp.warnings, f"Gemini failed ({e}) — used free NL parser."]
        return nl_resp


# Backward-compatible alias for tests
def _rule_based_parse(text: str) -> AICommandResponse:
    return _response_from_nl(text)
