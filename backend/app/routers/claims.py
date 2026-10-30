
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import (
    Claim,
    ClaimImage,
    ClaimStatus,
    Message,
    MessageRole,
    User,
    UserRole,
)
from app.schemas import ChatIn, ClaimOut, ClaimSummary, MessageOut
from app.services.claims import (
    apply_extraction,
    claim_fields,
    evaluate_and_maybe_close,
)
from app.services.llm import extract_claim
from app.services.policy import POLICY, REQUIRED_FIELDS
from app.services.vision import analyze_image
from app.services.websocket_manager import broadcast_claim_update

router = APIRouter(prefix="/claims", tags=["claims"])

ALLOWED = {
    item.strip()
    for item in settings.allowed_image_types.split(",")
    if item.strip()
}

FIELD_LABELS = {
    "product_name": "the product name",
    "order_id": "your order ID",
    "purchase_date": "the purchase date",
    "category": "the product category",
    "defect_description": "a description of the defect",
    "requested_resolution": "your preferred resolution",
}


def _owned_claim(db: Session, claim_id: int, user: User) -> Claim:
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

    if user.role != UserRole.customer or claim.customer_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not your claim",
        )

    # Ensure messages are returned in chronological order.
    claim.messages.sort(key=lambda message: message.id)

    return claim


def _upload_dir() -> Path:
    path = Path(settings.upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _missing_fields(claim: Claim) -> list[str]:
    fields = claim_fields(claim)

    return [
        field
        for field in REQUIRED_FIELDS
        if fields.get(field) in (None, "", [])
    ]



def _next_customer_prompt(claim: Claim) -> str | None:
    """
    Generate the next conversational prompt from backend state.

    Gemini extracts information, but the backend determines
    what information or evidence is still required.
    """

    # Do not request additional information after a final decision
    # or when the claim has been escalated for human review.
    if claim.status in (
        ClaimStatus.approved,
        ClaimStatus.rejected,
        ClaimStatus.escalated,
    ):
        return None

    missing = _missing_fields(claim)

    if missing:
        field = missing[0]
        label = FIELD_LABELS.get(field, field.replace("_", " "))

        return (
            f"Thank you. I have recorded the information provided. "
            f"Could you please provide {label} so I can continue "
            f"processing your claim?"
        )

    category = (claim.category or "").lower().strip()
    category_policy = POLICY.get(category)

    if (
        category_policy
        and category_policy.get("image_required")
        and not claim.images
    ):
        return (
            "Thank you! I have collected all the necessary claim "
            "details. Please upload a clear photograph showing the "
            "reported defect so I can assess the evidence and proceed "
            "with your claim."
        )

    return None



def _decision_reply(claim: Claim) -> str:
    if claim.status == ClaimStatus.approved:
        return (
            "Your claim has been approved after the required "
            "information, evidence and policy checks. "
            "The refund or replacement is simulated only; "
            "no real payment has been made."
        )

    if claim.status == ClaimStatus.rejected:
        return (
            "Your claim could not be approved because it did not "
            "meet the applicable policy requirements. "
            f"Reason: {claim.decision_reason or 'Policy requirements were not satisfied.'}"
        )

    if claim.status == ClaimStatus.escalated:
        return (
            "Your claim requires additional review by a support agent. "
            "Your conversation, uploaded evidence and analysis will be "
            "available to the agent, so you do not need to repeat "
            "the information already provided."
        )

    return (
        "Your claim information has been recorded. "
        "Please provide any requested details or evidence to continue."
    )


def _add_assistant_message(
    db: Session,
    claim: Claim,
    content: str,
) -> None:
    db.add(
        Message(
            claim_id=claim.id,
            role=MessageRole.assistant,
            content=content,
        )
    )


@router.post("", response_model=ClaimOut)
async def create_claim(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != UserRole.customer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can open claims",
        )

    claim = Claim(
        customer_id=user.id,
        status=ClaimStatus.collecting,
    )

    db.add(claim)
    db.flush()

    greeting = (
        "Hello, I can help with a refund or defect claim. Tell me the "
        "order ID, product, what went wrong, and whether you want a "
        "refund, replacement, or store credit. "
        "Demo order IDs: ORD-10021 to ORD-10026."
    )

    db.add(
        Message(
            claim_id=claim.id,
            role=MessageRole.assistant,
            content=greeting,
        )
    )

    db.commit()

    return _owned_claim(db, claim.id, user)


@router.get("", response_model=list[ClaimSummary])
def list_claims(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != UserRole.customer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can access customer claim history",
        )

    return (
        db.query(Claim)
        .filter(Claim.customer_id == user.id)
        .order_by(Claim.updated_at.desc())
        .all()
    )


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(
    claim_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != UserRole.customer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can access this endpoint",
        )

    return _owned_claim(db, claim_id, user)


@router.post("/{claim_id}/messages", response_model=list[MessageOut])
async def send_message(
    claim_id: int,
    body: ChatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = _owned_claim(db, claim_id, user)

    if claim.status in (ClaimStatus.approved, ClaimStatus.rejected):
        raise HTTPException(
            status_code=409,
            detail="Claim is already closed",
        )

    content = body.content.strip()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty",
        )

    db.add(
        Message(
            claim_id=claim.id,
            role=MessageRole.customer,
            content=content,
        )
    )

    db.flush()

    history = [
        {
            "role": message.role.value,
            "content": message.content,
        }
        for message in (
            db.query(Message)
            .filter(Message.claim_id == claim.id)
            .order_by(Message.id)
            .all()
        )
    ]

    extracted = await extract_claim(
        history,
        claim_fields(claim),
    )

    apply_extraction(claim, extracted)

    # Always run the service so the backend can determine
    # whether information or evidence is still missing.
    evaluate_and_maybe_close(db, claim)

    # Do not trust the LLM to announce a final outcome.
    # Generate the response from the actual backend state.
    next_prompt = _next_customer_prompt(claim)

    if next_prompt:
        _add_assistant_message(
            db,
            claim,
            next_prompt,
        )
    else:
        _add_assistant_message(
            db,
            claim,
            _decision_reply(claim),
        )

    db.commit()
    db.refresh(claim)

    await broadcast_claim_update(claim.id)

    return (
        db.query(Message)
        .filter(Message.claim_id == claim.id)
        .order_by(Message.id)
        .all()
    )


@router.post("/{claim_id}/images", response_model=ClaimOut)
async def upload_image(
    claim_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = _owned_claim(db, claim_id, user)

    if claim.status in (ClaimStatus.approved, ClaimStatus.rejected):
        raise HTTPException(
            status_code=409,
            detail="Claim is already closed",
        )

    if file.content_type not in ALLOWED:
        raise HTTPException(
            status_code=400,
            detail="Only JPEG, PNG, or WebP images are allowed",
        )

    data = await file.read()

    if not data:
        raise HTTPException(
            status_code=400,
            detail="Empty file",
        )

    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=400,
            detail="File exceeds 5 MB limit",
        )

    stored = (
        f"{uuid.uuid4().hex}_"
        f"{Path(file.filename or 'evidence').name}"
    )

    destination = _upload_dir() / stored
    destination.write_bytes(data)

    context = json.dumps(claim_fields(claim))

    vision = await analyze_image(
        destination,
        file.filename or stored,
        context,
    )

    image = ClaimImage(
        claim_id=claim.id,
        filename=file.filename or "upload",
        stored_name=stored,
        content_type=file.content_type,
        size_bytes=len(data),
        vision_json=json.dumps(vision),
    )

    claim.images.append(image)
    claim.vision_json = json.dumps(vision)

    analysis_message = (
        "I analysed the uploaded photograph. "
        f"Defect visible: {vision.get('defect_visible')}. "
        f"Usable as evidence: {vision.get('usable_as_evidence')}. "
        f"Confidence: {vision.get('confidence')}. "
        f"Notes: {vision.get('quality_notes')}."
    )

    _add_assistant_message(
        db,
        claim,
        analysis_message,
    )

    # Evaluate only after the vision result has been recorded.
    evaluate_and_maybe_close(db, claim)

    # If required text information is still missing, request it.
    # Otherwise communicate the actual decision or escalation.
    next_prompt = _next_customer_prompt(claim)

    if next_prompt:
        _add_assistant_message(
            db,
            claim,
            next_prompt,
        )
    else:
        _add_assistant_message(
            db,
            claim,
            _decision_reply(claim),
        )

    db.commit()

    return _owned_claim(db, claim.id, user)


@router.get("/{claim_id}/images/{image_id}")
def get_image(
    claim_id: int,
    image_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = _owned_claim(db, claim_id, user)

    image = db.get(ClaimImage, image_id)

    if not image or image.claim_id != claim.id:
        raise HTTPException(
            status_code=404,
            detail="Image not found",
        )

    path = _upload_dir() / image.stored_name

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="File missing",
        )

    return FileResponse(
        path,
        media_type=image.content_type,
        filename=image.filename,
    )
