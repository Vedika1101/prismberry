import jwt

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Claim, User, UserRole
from app.security import decode_token
from app.services.websocket_manager import (
    connect_claim_socket,
    disconnect_claim_socket,
)

router = APIRouter()


def _user_from_token(db: Session, token: str) -> User | None:
    try:
        payload = decode_token(token)
        return db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


@router.websocket("/ws/claims/{claim_id}")
async def claim_socket(websocket: WebSocket, claim_id: int):
    token = websocket.query_params.get("token", "")
    await websocket.accept()

    db: Session = SessionLocal()
    connected = False

    try:
        user = _user_from_token(db, token)

        if not user:
            await websocket.send_json({"error": "unauthorized"})
            await websocket.close(code=4401)
            return

        claim = db.get(Claim, claim_id)

        if not claim or (
            user.role != UserRole.agent
            and claim.customer_id != user.id
        ):
            await websocket.send_json({"error": "forbidden"})
            await websocket.close(code=4403)
            return

        await connect_claim_socket(claim_id, websocket)
        connected = True

        await websocket.send_json({
            "type": "ready",
            "claim_id": claim_id,
        })

        # Messages continue to use the REST API.
        # This connection receives real-time notifications.
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        if connected:
            await disconnect_claim_socket(claim_id, websocket)

        db.close()