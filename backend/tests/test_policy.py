from datetime import date

from app.models import DecisionOutcome
from app.services.decision import decide
from app.services.policy import evaluate_policy


def test_approve_when_all_rules_pass_and_confidence_high():
    policy = evaluate_policy(
        {
            "product_name": "Aurora Wireless Headphones",
            "order_id": "ORD-10021",
            "purchase_date": date(2026, 10, 5),
            "category": "electronics",
            "defect_description": "cracked ear cup",
            "requested_resolution": "refund",
        },
        has_image=True,
        vision={"usable_as_evidence": True, "defect_visible": True, "uncertain": False, "confidence": 0.9},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.86, threshold=0.75)
    assert not policy["failed_rules"]
    assert outcome["decision"] == DecisionOutcome.APPROVE


def test_reject_ineligible_category():
    policy = evaluate_policy(
        {
            "product_name": "Harvest Berry Mix",
            "order_id": "ORD-10024",
            "purchase_date": date(2026, 10, 18),
            "category": "perishable",
            "defect_description": "warm pack",
            "requested_resolution": "refund",
        },
        has_image=True,
        vision={"usable_as_evidence": True, "defect_visible": True, "confidence": 0.9},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.9, threshold=0.75)
    assert "ineligible_category" in policy["failed_rules"]
    assert outcome["decision"] == DecisionOutcome.REJECT


def test_reject_outside_return_window():
    policy = evaluate_policy(
        {
            "product_name": "Marble Desk Lamp",
            "order_id": "ORD-10026",
            "purchase_date": date(2025, 12, 1),
            "category": "home",
            "defect_description": "switch broken",
            "requested_resolution": "refund",
        },
        has_image=True,
        vision={"usable_as_evidence": True, "defect_visible": True, "confidence": 0.9},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.9)
    assert "outside_return_window" in policy["failed_rules"]
    assert outcome["decision"] == DecisionOutcome.REJECT


def test_escalate_missing_fields():
    policy = evaluate_policy(
        {"product_name": "Lamp", "order_id": None, "purchase_date": None, "category": "home", "defect_description": "broken", "requested_resolution": "refund"},
        has_image=True,
        vision={"usable_as_evidence": True, "defect_visible": True, "confidence": 0.9},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.9)
    assert "order_id" in policy["missing_fields"]
    assert outcome["decision"] == DecisionOutcome.ESCALATE


def test_escalate_uncertain_image_and_low_confidence():
    policy = evaluate_policy(
        {
            "product_name": "Shirt",
            "order_id": "ORD-10022",
            "purchase_date": date(2026, 10, 10),
            "category": "apparel",
            "defect_description": "stain",
            "requested_resolution": "replacement",
        },
        has_image=True,
        vision={"usable_as_evidence": False, "uncertain": True, "defect_visible": False, "confidence": 0.2},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.2)
    assert outcome["decision"] == DecisionOutcome.ESCALATE
    assert "uncertain_image_evidence" in policy["escalate_reasons"]


def test_llm_cannot_force_approve_when_policy_fails():
    policy = evaluate_policy(
        {
            "product_name": "Digital pack",
            "order_id": "ORD-10025",
            "purchase_date": date(2026, 10, 1),
            "category": "digital",
            "defect_description": "file corrupt",
            "requested_resolution": "refund",
        },
        has_image=True,
        vision={"usable_as_evidence": True, "defect_visible": True, "confidence": 0.99},
        today=date(2026, 10, 20),
    )
    outcome = decide(policy, confidence=0.99)
    assert outcome["decision"] == DecisionOutcome.REJECT
