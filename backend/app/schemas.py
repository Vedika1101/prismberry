from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

from app.models import ClaimStatus, DecisionOutcome, MessageRole, UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=120)
    role: UserRole = UserRole.customer


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: UserRole

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class MessageOut(BaseModel):
    id: int
    role: MessageRole
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ImageOut(BaseModel):
    id: int
    filename: str
    content_type: str
    size_bytes: int
    vision_json: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ClaimOut(BaseModel):
    id: int
    customer_id: int
    status: ClaimStatus
    product_name: str | None
    order_id: str | None
    purchase_date: date | None
    category: str | None
    defect_description: str | None
    requested_resolution: str | None
    extraction_json: str | None
    vision_json: str | None
    policy_json: str | None
    decision: DecisionOutcome | None
    decision_reason: str | None
    confidence: float | None
    agent_note: str | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    messages: list[MessageOut] = []
    images: list[ImageOut] = []

    model_config = {"from_attributes": True}


class ClaimSummary(BaseModel):
    id: int
    status: ClaimStatus
    product_name: str | None
    order_id: str | None
    decision: DecisionOutcome | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class AgentResolveIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|request_info)$")
    note: str = Field(min_length=8, max_length=2000)
