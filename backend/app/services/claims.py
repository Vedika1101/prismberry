
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Claim, ClaimStatus, DecisionOutcome, Message, MessageRole
from app.services.decision import decide
from app.services.policy import evaluate_policy


def claim_fields(claim: Claim) -> dict[str, Any]:
    return {
        "product_name": claim.product_name,
        "order_id": claim.order_id,
        "purchase_date": (
            claim.purchase_date.isoformat()
            if claim.purchase_date else None
        ),
        "category": claim.category,
        "defect_description": claim.defect_description,
        "requested_resolution": claim.requested_resolution,
        "confidence": claim.confidence,
    }


def apply_extraction(claim: Claim, extracted: dict[str, Any]) -> None:
    if extracted.get("product_name"):
        claim.product_name = str(extracted["product_name"])[:200]

    if extracted.get("order_id"):
        claim.order_id = str(extracted["order_id"])[:80]

    if extracted.get("category"):
        claim.category = str(extracted["category"]).lower()[:80]

    if extracted.get("defect_description"):
        claim.defect_description = str(extracted["defect_description"])

    if extracted.get("requested_resolution"):
        claim.requested_resolution = (
            str(extracted["requested_resolution"])
            .lower()
            .replace(" ", "_")[:80]
        )

    raw_date = extracted.get("purchase_date")

    if raw_date:
        try:
            claim.purchase_date = date.fromisoformat(str(raw_date)[:10])
        except ValueError:
            pass

    if extracted.get("confidence") is not None:
        claim.confidence = float(extracted["confidence"])

    claim.extraction_json = json.dumps(extracted)


def combined_confidence(claim: Claim) -> float:
    extraction = (
        json.loads(claim.extraction_json)
        if claim.extraction_json else {}
    )

    extract_conf = float(extraction.get("confidence") or 0.5)

    vision = (
        json.loads(claim.vision_json)
        if claim.vision_json else {}
    )

    if not vision:
        return extract_conf

    vision_conf = float(vision.get("confidence") or extract_conf)

    return min(extract_conf, vision_conf)


def _add_system_message_once(
    db: Session,
    claim: Claim,
    content: str,
) -> None:
    existing = (
        db.query(Message)
        .filter(
            Message.claim_id == claim.id,
            Message.role == MessageRole.system,
            Message.content == content,
        )
        .first()
    )

    if existing is None:
        db.add(
            Message(
                claim_id=claim.id,
                role=MessageRole.system,
                content=content,
            )
        )


def evaluate_and_maybe_close(db: Session, claim: Claim) -> Claim:
    """
    Evaluate a claim using deterministic policy rules.

    Claims remain in collecting status while required text
    information or required image evidence is missing.

    Final decisions are made only after the claim is ready.
    """

    vision = (
        json.loads(claim.vision_json)
        if claim.vision_json else None
    )

    policy = evaluate_policy(
        claim_fields(claim),
        has_image=bool(claim.images),
        vision=vision,
    )

    claim.policy_json = json.dumps(policy)

    missing_fields = policy.get("missing_fields") or []
    missing_evidence = policy.get("missing_evidence") or []
    failed_rules = policy.get("failed_rules") or []

    # Stage 1: Collect missing claim information.
    if missing_fields:
        claim.status = ClaimStatus.collecting
        claim.decision = None
        claim.decision_reason = (
            "Awaiting required information: "
            + ", ".join(missing_fields)
        )
        claim.resolved_at = None
        return claim

    # Stage 2: Apply explicit policy failures.
    # A confirmed policy violation can be rejected without
    # waiting for evidence that the category does not require.
    if failed_rules:
        outcome = decide(
            policy,
            confidence=combined_confidence(claim),
        )

        claim.decision = outcome["decision"]
        claim.decision_reason = outcome["reason"]
        claim.confidence = outcome["confidence"]
        claim.status = ClaimStatus.rejected
        claim.resolved_at = datetime.now(timezone.utc)

        _add_system_message_once(
            db,
            claim,
            "Claim rejected by policy: " + (claim.decision_reason or ""),
        )

        return claim

    # Stage 3: Request required evidence before making a decision.
    if missing_evidence:
        claim.status = ClaimStatus.collecting
        claim.decision = None
        claim.decision_reason = (
            "Awaiting required evidence: "
            + ", ".join(missing_evidence)
        )
        claim.resolved_at = None
        return claim

    # Stage 4: All required information and evidence are available.
    outcome = decide(
        policy,
        confidence=combined_confidence(claim),
    )

    claim.decision = outcome["decision"]
    claim.decision_reason = outcome["reason"]
    claim.confidence = outcome["confidence"]

    if claim.decision == DecisionOutcome.APPROVE:
        claim.status = ClaimStatus.approved
        claim.resolved_at = datetime.now(timezone.utc)

        _add_system_message_once(
            db,
            claim,
            "Claim approved by the decision engine. "
            "Refund is simulated only — no payment was sent.",
        )

    elif claim.decision == DecisionOutcome.REJECT:
        claim.status = ClaimStatus.rejected
        claim.resolved_at = datetime.now(timezone.utc)

        _add_system_message_once(
            db,
            claim,
            "Claim rejected by policy: " + (claim.decision_reason or ""),
        )

    else:
        claim.status = ClaimStatus.escalated
        claim.resolved_at = None

        _add_system_message_once(
            db,
            claim,
            "Claim escalated to a support agent with full conversation and analysis.",
        )

    return claim
