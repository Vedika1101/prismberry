from fastapi import WebSocket

_connections: dict[int, set[WebSocket]] = {}


async def connect_claim_socket(claim_id: int, websocket: WebSocket) -> None:
    _connections.setdefault(claim_id, set()).add(websocket)


async def disconnect_claim_socket(claim_id: int, websocket: WebSocket) -> None:
    connections = _connections.get(claim_id)

    if connections:
        connections.discard(websocket)

        if not connections:
            _connections.pop(claim_id, None)


async def broadcast_claim_update(claim_id: int) -> None:
    connections = list(_connections.get(claim_id, set()))

    for websocket in connections:
        try:
            await websocket.send_json({
                "type": "claim_updated",
                "claim_id": claim_id,
            })
        except Exception:
            await disconnect_claim_socket(claim_id, websocket)