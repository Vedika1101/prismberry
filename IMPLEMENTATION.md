# Implementation checklist

- [x] Auth: register, login, JWT, hashed passwords, customer/agent roles
- [x] Customer claims: create, chat (REST + WebSocket), context-aware extraction
- [x] Image upload validation, protected access, vision analysis (API or labelled demo fallback)
- [x] Deterministic sample refund policy + decision engine (APPROVE / REJECT / ESCALATE)
- [x] LLM cannot override policy; refunds simulated only
- [x] Agent dashboard: queue, review, approve/reject/request info with mandatory note
- [x] PostgreSQL models, Alembic migration, seed demo data
- [x] Docker Compose, `.env.example`
- [x] Backend tests: policy, auth, access control, claims, escalation, agent resolution
- [x] React + Vite + Tailwind customer and agent UI
