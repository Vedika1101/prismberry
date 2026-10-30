from __future__ import annotations

from typing import Any

from app.config import settings
from app.models import DecisionOutcome


def decide(
    policy_result: dict[str, Any],
    *,
    confidence: float | None,
    threshold: float | None = None,
) -> dict[str, Any]:
    """Approve only when every policy requirement passes and confidence is high.

    Reject only when an explicit policy rule fails.
    Escalate missing info, uncertain evidence, low confidence, and ambiguity.
    LLM output never changes these branches.
    """
    threshold = settings.confidence_threshold if threshold is None else threshold
    failed = list(policy_result.get("failed_rules") or [])
    missing = list(policy_result.get("missing_fields") or [])
    escalate = list(policy_result.get("escalate_reasons") or [])
    conf = 0.0 if confidence is None else float(confidence)

    if failed:
        return {
            "decision": DecisionOutcome.REJECT,
            "reason": "Explicit policy rule failed: " + ", ".join(failed),
            "confidence": conf,
        }
    if missing:
        return {
            "decision": DecisionOutcome.ESCALATE,
            "reason": "Missing required information: " + ", ".join(missing),
            "confidence": conf,
        }
    if escalate:
        return {
            "decision": DecisionOutcome.ESCALATE,
            "reason": "Insufficient or uncertain evidence: " + ", ".join(escalate),
            "confidence": conf,
        }
    if conf < threshold:
        return {
            "decision": DecisionOutcome.ESCALATE,
            "reason": f"Analysis confidence {conf:.2f} is below threshold {threshold:.2f}",
            "confidence": conf,
        }
    return {
        "decision": DecisionOutcome.APPROVE,
        "reason": "All policy checks passed and confidence exceeds threshold. Refund simulated only.",
        "confidence": conf,
    }
