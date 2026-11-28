# ProcuLink (JUMUA)

B2B raw material aggregation and procurement platform. Small manufacturers pool their
material requests (RFQs) so that, together, they reach a supplier's bulk-price threshold.

```
procuLink/
├── backend/    # FastAPI + PostgreSQL REST API — spec in backend/docs/backend.md
└── frontend/   # React (Vite) web app for manufacturers, suppliers and admins
```

## What's implemented

| API module (docs/backend.md) | Status |
|---|---|
| 1. Auth & users — phone login, refresh/logout, lockout, OTP reset, profiles | ✅ |
| 2. Catalog | ✅ |
| 3. RFQ — parse (Azure OpenAI, local fallback), submit, edit, cancel | ✅ |
| 4. Aggregation pools — auto-join, auto-lock, admin lock | ✅ |
| 5. Orders — contributions, supplier status, delivery confirmation | ✅ |
| 6. Payments (PayHero / M-Pesa) | ⏳ not started — admins can mark an order paid as a stand-in |
| 7. Trust score | ✅ |
| 8. Notifications / SMS / USSD | ⏳ not started — `TODO(notifications)` marks the hook points |
| 9. Admin | ✅ |

The API is served at `/api` (per the spec); `/api/v1` is kept as an alias for older clients.
Responses use camelCase keys and the standard `{ success, data, meta, error }` envelope.

## Run locally

**Backend** (needs PostgreSQL):

```bash
cd backend
cp .env.example .env            # set DATABASE_URL and SECRET_KEY
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed_demo   # optional demo data (development only)
uv run uvicorn app.main:app --port 8030 --reload
```

Leave `AZURE_OPENAI_*` empty to use the built-in keyword matcher for RFQ parsing.
For a local database without SSL, `DATABASE_SSL=auto` (the default) detects `localhost`.

**Frontend:**

```bash
cd frontend
cp .env.example .env            # VITE_API_URL=http://localhost:8030/api
npm install
npm run dev
```

**Tests** (against a running server):

```bash
cd backend
BASE_URL=http://localhost:8030/api ADMIN_PHONE=+254700000001 ADMIN_PASSWORD='Admin@1234' \
  uv run python tests/test_e2e_api.py
```

## Demo accounts (seed_demo.py)

| Role | Phone | Password |
|---|---|---|
| Manufacturer — Mwangi Metal Works | 0722000001 | Maker@1234 |
| Supplier — Kariuki Hardware Ltd | 0711000001 | Supplier@123 |
| Admin | 0700000001 | Admin@1234 |

Create a real admin with `uv run python -m app.scripts.create_admin --phone ... --password ...`.

## Order lifecycle

1. A manufacturer submits an RFQ → it joins the open pool for that catalog item (or opens one).
2. When the pool's total reaches the item's bulk threshold it **locks** → one `Order` plus an
   `OrderContribution` per RFQ, priced at the bulk rate.
3. `AWAITING_PAYMENT` → `PAID` (PayHero, once built; admin override for now) → supplier marks
   `FULFILLED` (dispatched) → each manufacturer confirms delivery → `DELIVERED`.
4. Confirmed deliveries and cancellations update both parties' trust scores.
