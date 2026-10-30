# Prismberry Claims

AI-powered conversational refund and claims support. The LLM extracts claim details; a deterministic Python policy engine decides APPROVE, REJECT, or ESCALATE. Refunds are simulated.

## Demo accounts

| Role | Email | Password |
| --- | --- | --- |
| Customer | customer@demo.com | Demo123! |
| Agent | agent@demo.com | Agent123! |

Demo orders: `ORD-10021` (electronics, approvable), `ORD-10022` (apparel), `ORD-10023` (home), `ORD-10024` (perishable, reject), `ORD-10025` (digital, reject), `ORD-10026` (home, outside window).

Without `LLM_API_KEY` / `VISION_API_KEY`, extraction and vision use labelled **demo fallbacks**. Filenames containing `dark`, `blur`, or `unclear` produce uncertain evidence; `crack`, `defect`, or `damage` produce high-confidence defect findings.

## Docker

```bash
cp .env.example .env
docker compose up --build
```

App: http://localhost:8080 · API: http://localhost:8000/docs

## Local development

PostgreSQL must be running, or point `DATABASE_URL` at Docker Postgres.

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
copy ..\.env.example .env   # then edit DATABASE_URL if needed
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173

```bash
cd backend
pytest -q
```

```bash
cd frontend
npm run build
```
