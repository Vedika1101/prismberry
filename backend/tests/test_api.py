from io import BytesIO

from app.models import Claim, ClaimStatus


def auth_header(client, email, password):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_register_login_and_me(client):
    res = client.post(
        "/api/auth/register",
        json={"email": "new@demo.com", "password": "Secret123", "full_name": "New User"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "new@demo.com"
    assert me.json()["role"] == "customer"


def test_cannot_self_register_agent(client):
    res = client.post(
        "/api/auth/register",
        json={"email": "evil@demo.com", "password": "Secret123", "full_name": "Evil", "role": "agent"},
    )
    assert res.status_code == 403


def test_invalid_login(client):
    client.post("/api/auth/register", json={"email": "a@demo.com", "password": "Secret123", "full_name": "A"})
    res = client.post("/api/auth/login", json={"email": "a@demo.com", "password": "wrongpass"})
    assert res.status_code == 401


def test_claim_ownership(client):
    client.post("/api/auth/register", json={"email": "one@demo.com", "password": "Secret123", "full_name": "One"})
    client.post("/api/auth/register", json={"email": "two@demo.com", "password": "Secret123", "full_name": "Two"})
    h1 = auth_header(client, "one@demo.com", "Secret123")
    h2 = auth_header(client, "two@demo.com", "Secret123")
    created = client.post("/api/claims", headers=h1).json()
    denied = client.get(f"/api/claims/{created['id']}", headers=h2)
    assert denied.status_code == 403


def test_create_claim_and_extract(client):
    client.post("/api/auth/register", json={"email": "c@demo.com", "password": "Secret123", "full_name": "Cust"})
    headers = auth_header(client, "c@demo.com", "Secret123")
    claim = client.post("/api/claims", headers=headers).json()
    res = client.post(
        f"/api/claims/{claim['id']}/messages",
        headers=headers,
        json={"content": "My order ORD-10021 headphones cracked. I want a refund."},
    )
    assert res.status_code == 200
    detail = client.get(f"/api/claims/{claim['id']}", headers=headers).json()
    assert detail["order_id"] == "ORD-10021"
    assert detail["product_name"]
    assert detail["category"] == "electronics"


def test_reject_ineligible_via_chat(client):
    client.post("/api/auth/register", json={"email": "c2@demo.com", "password": "Secret123", "full_name": "Cust"})
    headers = auth_header(client, "c2@demo.com", "Secret123")
    claim = client.post("/api/claims", headers=headers).json()
    client.post(
        f"/api/claims/{claim['id']}/messages",
        headers=headers,
        json={"content": "ORD-10024 berry mix arrived warm, refund please."},
    )
    detail = client.get(f"/api/claims/{claim['id']}", headers=headers).json()
    assert detail["status"] == "rejected"
    assert detail["decision"] == "REJECT"


def test_agent_cannot_create_claim(client, agent_user):
    headers = auth_header(client, "agent@test.com", "Agent123!")
    res = client.post("/api/claims", headers=headers)
    assert res.status_code == 403


def test_escalation_and_agent_resolution(client, agent_user):
    client.post("/api/auth/register", json={"email": "c3@demo.com", "password": "Secret123", "full_name": "Cust"})
    headers = auth_header(client, "c3@demo.com", "Secret123")
    claim = client.post("/api/claims", headers=headers).json()
    client.post(
        f"/api/claims/{claim['id']}/messages",
        headers=headers,
        json={"content": "ORD-10022 linen shirt has a stain, I want a replacement."},
    )
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    upload = client.post(
        f"/api/claims/{claim['id']}/images",
        headers=headers,
        files={"file": ("dark_photo.png", BytesIO(png), "image/png")},
    )
    assert upload.status_code == 200
    detail = client.get(f"/api/claims/{claim['id']}", headers=headers).json()
    assert detail["status"] == "escalated"

    agent = auth_header(client, "agent@test.com", "Agent123!")
    queue = client.get("/api/agent/claims", headers=agent)
    assert any(item["id"] == claim["id"] for item in queue.json())
    customer_queue = client.get("/api/agent/claims", headers=headers)
    assert customer_queue.status_code == 403

    missing_note = client.post(
        f"/api/agent/claims/{claim['id']}/resolve",
        headers=agent,
        json={"action": "approve", "note": "short"},
    )
    assert missing_note.status_code == 422

    resolved = client.post(
        f"/api/agent/claims/{claim['id']}/resolve",
        headers=agent,
        json={"action": "approve", "note": "Photo reviewed with customer; stain confirmed, replacement approved."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "approved"
    customer_view = client.get(f"/api/claims/{claim['id']}", headers=headers).json()
    assert customer_view["status"] == "approved"
    assert customer_view["agent_note"]


def test_unauthenticated_rejected(client):
    assert client.get("/api/claims").status_code == 401
