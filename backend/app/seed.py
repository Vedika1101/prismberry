from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models import Base, Claim, ClaimStatus, DecisionOutcome, Message, MessageRole, User, UserRole
from app.security import hash_password


def seed(db: Session) -> None:
    if db.query(User).filter(User.email == "customer@demo.com").first():
        return
    customer = User(
        email="customer@demo.com",
        hashed_password=hash_password("Demo123!"),
        full_name="Asha Mehta",
        role=UserRole.customer,
    )
    agent = User(
        email="agent@demo.com",
        hashed_password=hash_password("Agent123!"),
        full_name="Rohan Kapoor",
        role=UserRole.agent,
    )
    db.add_all([customer, agent])
    db.flush()

    approved = Claim(
        customer_id=customer.id,
        status=ClaimStatus.approved,
        product_name="Aurora Wireless Headphones",
        order_id="ORD-10021",
        purchase_date=date(2026, 10, 10),
        category="electronics",
        defect_description="Left ear cup cracked after first week of use.",
        requested_resolution="refund",
        decision=DecisionOutcome.APPROVE,
        decision_reason="All policy checks passed and confidence exceeds threshold. Refund simulated only.",
        confidence=0.86,
        extraction_json='{"source":"seed"}',
        policy_json='{"failed_rules":[],"missing_fields":[]}',
        resolved_at=datetime.now(timezone.utc),
    )
    escalated = Claim(
        customer_id=customer.id,
        status=ClaimStatus.escalated,
        product_name="Cedar Linen Shirt",
        order_id="ORD-10022",
        purchase_date=date(2026, 10, 18),
        category="apparel",
        defect_description="Possible stain near the collar; photo is dark.",
        requested_resolution="replacement",
        decision=DecisionOutcome.ESCALATE,
        decision_reason="Insufficient or uncertain evidence: uncertain_image_evidence",
        confidence=0.28,
        extraction_json='{"source":"seed"}',
        vision_json='{"uncertain":true,"usable_as_evidence":false,"confidence":0.28,"source":"demo_fallback"}',
        policy_json='{"failed_rules":[],"missing_fields":[],"escalate_reasons":["uncertain_image_evidence"]}',
    )
    rejected = Claim(
        customer_id=customer.id,
        status=ClaimStatus.rejected,
        product_name="Harvest Berry Mix",
        order_id="ORD-10024",
        purchase_date=date(2026, 10, 18),
        category="perishable",
        defect_description="Pack arrived warm.",
        requested_resolution="refund",
        decision=DecisionOutcome.REJECT,
        decision_reason="Explicit policy rule failed: ineligible_category",
        confidence=0.7,
        resolved_at=datetime.now(timezone.utc),
    )
    db.add_all([approved, escalated, rejected])
    db.flush()
    db.add_all(
        [
            Message(claim_id=approved.id, role=MessageRole.assistant, content="I can help with your claim."),
            Message(claim_id=approved.id, role=MessageRole.customer, content="ORD-10021 headphones cracked. Refund please."),
            Message(claim_id=approved.id, role=MessageRole.system, content="Claim approved. Refund simulated only."),
            Message(claim_id=escalated.id, role=MessageRole.customer, content="ORD-10022 shirt has a stain. Photo is dark."),
            Message(claim_id=escalated.id, role=MessageRole.system, content="Escalated for uncertain image evidence."),
            Message(claim_id=rejected.id, role=MessageRole.customer, content="ORD-10024 berry mix arrived warm. Refund."),
            Message(claim_id=rejected.id, role=MessageRole.system, content="Rejected: perishable items are not eligible."),
        ]
    )
    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed(session)
        print("Seeded demo users: customer@demo.com / Demo123! and agent@demo.com / Agent123!")
    finally:
        session.close()
