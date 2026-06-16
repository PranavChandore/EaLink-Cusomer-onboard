# EarthLink Automation Platform

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Docker Desktop (for PostgreSQL + Redis)

### 1. Start Database Services
```bash
docker compose up -d postgres
docker compose up -d redis   # dedicated EarthLink Redis on port 6380
```

`backend/.env` sets `REQUIRE_POSTGRES=true` so the app uses PostgreSQL only (no SQLite fallback).

| Service    | URL / Port | Credentials |
|------------|------------|-------------|
| PostgreSQL | `localhost:5432` | user `earthlink`, password `earthlink_pass`, db `earthlink_platform` |
| Redis      | `localhost:6380` | dedicated `earthlink_redis` container (no password) |

### 2. Start Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start Frontend
```bash
cd frontend
npm install
npm run dev
```

### Access
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Login**: admin / earthlink123

---

## 📖 Features

### Workflow Builder
- Drag-and-drop workflow steps
- All operations: ONBOARD → WALLET_TOPUP → PLAN_PURCHASE → WAIT → PLAN_RENEW → PLAN_CHANGE → PLAN_C_RENEW → REVERSAL
- Per-step payload overrides (JSON editor)
- Save/load workflow templates
- Visual flow preview

### Execution
- Environment selection: DEV / QAS
- Customer sources: New / Existing / CSV Upload / Previous Execution
- Configurable concurrency (1-200 workers)
- Live WebSocket progress updates
- Abort running executions

### Customer Inventory
- AG Grid table with all created customers
- End User ID, Contract ID, Actual Contract ID
- Filter by environment, status, execution
- CSV import/export

### SAP HANA Integration
- Automatic polling after PLAN_PURCHASE
- Fetches `actual_contract_id` from `ZEL_EVENT_RAW`
- Used automatically in PLAN_RENEW / PLAN_CHANGE steps

### Token Management
- OAuth token generated once per environment
- Cached in Redis (~24h TTL)
- Auto-refreshes on HTTP 401

### Reports & Export
- Excel (.xlsx), CSV, PDF export
- Full audit trail: request/response payloads, timestamps, response codes

### AI Command Mode
- Natural language input (English, Hindi, Marathi, mixed)
- Generates workflow from text
- Always requires user approval before execution
- Rule-based fallback if no Gemini API key

---

## ⚙️ Configuration

Edit `backend/.env`:

```env
# Gemini AI Key (optional - for AI Command Mode)
GEMINI_API_KEY=your_key_here

# Platform Login
ADMIN_USERNAME=admin
ADMIN_PASSWORD=earthlink123
```

---

## 🏗️ Architecture

```
Frontend (React 18 + MUI + React Flow + AG Grid)
    ↓ REST API + WebSocket
Backend (FastAPI + asyncio + httpx)
    ├── PostgreSQL (customers, executions, logs)
    ├── Redis (token cache, WebSocket pub/sub)
    └── SAP HANA (actual contract lookup)
```

## 🔌 Environments

| Env | OAuth | Status |
|-----|-------|--------|
| DEV | elcmdapp.earthlink.iq:9090 | ✅ Enabled |
| QAS | elcmqaap1.earthlink.iq:9090 | ✅ Enabled |
| PROD | elcmpexapp.earthlink.iq:9091 | 🔒 Safety lock |

## 📋 Operation Flow

```
ONBOARD → WALLET_TOPUP → PLAN_PURCHASE → WAIT → PLAN_RENEW
                              ↓
                         HANA Polling
                    (fetches actual_contract_id)
```
