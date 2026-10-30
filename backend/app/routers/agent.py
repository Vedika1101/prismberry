
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.deps import require_agent
from app.models import (
    Claim,
    ClaimImage,
    ClaimStatus,
    DecisionOutcome,
    Message,
    MessageRole,
    User,
)
from app.schemas import AgentResolveIn, ClaimOut, ClaimSummary


router = APIRouter(prefix="/agent", tags=["agent"])


# --------------------------------------------------
# 1. Get all escalated claims
# --------------------------------------------------

@router.get("/claims", response_model=list[ClaimSummary])
def escalated_claims(
    user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    return (
        db.query(Claim)
        .filter(
            Claim.status.in_([
                ClaimStatus.escalated,
                ClaimStatus.info_requested,
            ])
        )
        .order_by(Claim.updated_at.desc())
        .all()
    )


# --------------------------------------------------
# 2. Review a specific claim
# --------------------------------------------------

@router.get("/claims/{claim_id}", response_model=ClaimOut)
def review_claim(
    claim_id: int,
    user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    claim = (
        db.query(Claim)
        .options(
            selectinload(Claim.messages),
            selectinload(Claim.images),
        )
        .filter(Claim.id == claim_id)
        .first()
    )

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found",
        )

    return claim


# --------------------------------------------------
# 3. Retrieve an uploaded image (Agent only)
# --------------------------------------------------

@router.get("/claims/{claim_id}/images/{image_id}")
def get_agent_image(
    claim_id: int,
    image_id: int,
    user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    # Verify that the claim exists.
    claim = db.query(Claim).filter(
        Claim.id == claim_id
    ).first()

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found",
        )

    # Verify that the image belongs to this claim.
    image = db.get(ClaimImage, image_id)

    if not image or image.claim_id != claim.id:
        raise HTTPException(
            status_code=404,
            detail="Image not found",
        )

    # Locate the stored image.
    upload_dir = Path(settings.upload_dir).resolve()
    path = (upload_dir / image.stored_name).resolve()

    # Ensure the resolved path remains inside the upload directory.
    if not path.is_relative_to(upload_dir):
        raise HTTPException(
            status_code=400,
            detail="Invalid image path",
        )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="File missing",
        )

    return FileResponse(
        path,
        media_type=image.content_type,
        filename=image.filename,
    )


# --------------------------------------------------
# 4. Resolve a claim (Approve / Reject / Request Info)
# --------------------------------------------------

@router.post("/claims/{claim_id}/resolve", response_model=ClaimOut)
def resolve_claim(
    claim_id: int,
    body: AgentResolveIn,
    user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    claim = (
        db.query(Claim)
        .options(
            selectinload(Claim.messages),
            selectinload(Claim.images),
        )
        .filter(Claim.id == claim_id)
        .first()
    )

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found",
        )

    # Prevent modification of already closed claims.
    if claim.status in (
        ClaimStatus.approved,
        ClaimStatus.rejected,
    ):
        raise HTTPException(
            status_code=409,
            detail="Claim already closed",
        )

    # Store agent information.
    claim.agent_note = body.note
    claim.resolved_by_id = user.id

    # Handle agent approval.
    if body.action == "approve":

        claim.status = ClaimStatus.approved
        claim.decision = DecisionOutcome.APPROVE

        claim.decision_reason = (
            "Agent approved. Refund simulated only. "
            + body.note
        )

        claim.resolved_at = datetime.now(timezone.utc)

        content = (
            "A support agent approved this claim. "
            "Refund is simulated only — no payment was sent."
        )

    # Handle agent rejection.
    elif body.action == "reject":

        claim.status = ClaimStatus.rejected
        claim.decision = DecisionOutcome.REJECT

        claim.decision_reason = (
            "Agent rejected. " + body.note
        )

        claim.resolved_at = datetime.now(timezone.utc)

        content = (
            "A support agent rejected this claim. "
            + body.note
        )

    # Handle request for additional information.
    elif body.action == "request_info":

        claim.status = ClaimStatus.info_requested
        claim.decision = DecisionOutcome.ESCALATE

        claim.decision_reason = (
            "Agent requested more information. "
            + body.note
        )

        claim.resolved_at = None

        content = (
            "A support agent needs more information: "
            + body.note
        )

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid action. Use approve, reject, or request_info.",
        )

    # Record the agent's action in conversation history.
    db.add(
        Message(
            claim_id=claim.id,
            role=MessageRole.agent,
            content=content,
        )
    )

    # Save changes.
    db.commit()
    db.refresh(claim)

    return claim
