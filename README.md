# 🌿 AyurVerify

**AI-Powered Botanical Authentication & Supply Chain Traceability for Ayurvedic Raw Materials**

AyurVerify combines YOLOv8 computer vision with a role-based supply-chain workflow to support medicinal plant material authentication. Collectors photograph raw crops, AI identifies supported species with confidence scores, and a batch passport follows custody from Collector → Wholesaler → Distributor → Manufacturer. Custody and verification events are stored in MongoDB; the current implementation is not a cryptographically immutable ledger.

---

## ✨ Key Features

| Feature | Description |
|---|---|
| 🤖 **AI Species Detection** | YOLOv8n model identifies Aloevera, Amla & more from uploaded crop images |
| 📦 **Digital Batch Passport** | Traceable batch records with public batch-ID lookup |
| 🔗 **Supply Chain Workflow** | Role-enforced custody handoffs (Collector → Wholesaler → Distributor → Manufacturer) |
| 🔬 **Expert Review System** | High-risk batches escalated to botanists for manual review |
| 🛡️ **Secure Auth** | JWT bearer tokens, bcrypt password hashing, role-based access control |
| 📊 **Admin Dashboard** | System metrics, user management, analytics |
| 🌐 **Public Batch Lookup** | Public lookup of safe batch metadata without login |

---

## 🏗️ Architecture

```
AyurVerify/
├── backend/                  # FastAPI Python backend
│   ├── app/
│   │   ├── main.py           # All API routes (FastAPI)
│   │   ├── models.py         # Pydantic request/response models
│   │   ├── database.py       # MongoDB connection + idempotent seeding
│   │   ├── security.py       # JWT, bcrypt hashing helpers
│   │   └── config.py         # Environment-based settings
│   └── tests/                # pytest test suite (44 tests)
├── src/                      # React + TypeScript frontend (Vite)
│   ├── pages/                # Role-aware pages (Collector, Expert, Admin)
│   ├── components/           # Reusable UI components
│   ├── services/             # Axios API service layer
│   ├── context/              # AuthContext + UIContext
│   └── routes/               # Protected role-based routing
├── runs/                     # YOLO training output weights
├── dataset/                  # Training data (gitignored)
└── docs/                     # Documentation
```

**Tech Stack:**
- **Backend:** FastAPI · MongoDB (PyMongo) · JWT (HS256) · bcrypt · Ultralytics YOLOv8 · OpenCV
- **Frontend:** React 19 · TypeScript · Vite · TailwindCSS · React Query · React Router v7 · Axios
- **ML:** YOLOv8n fine-tuned on Ayurvedic botanical imagery (Aloevera, Amla)
- **Testing:** pytest · FastAPI TestClient · 44 backend tests; Vitest · 3 frontend tests

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- MongoDB (local or Atlas)

### 1. Clone & Setup Backend

```bash
git clone https://github.com/maneaadityaa18/AYUVerify
cd AYUVerify

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Linux/macOS

# Install Python dependencies
pip install -r backend/requirements.txt

# Copy and configure environment
cp .env.example backend/.env
# Edit backend/.env: set MONGODB_URI and generate a JWT_SECRET
```

### 2. Configure Environment (`backend/.env`)

```env
MONGODB_URI=mongodb://localhost:27017/
DATABASE_NAME=ayurverify
JWT_SECRET=<generate: python -c "import secrets; print(secrets.token_hex(32))">
ACCESS_TOKEN_EXPIRE_MINUTES=120
ENVIRONMENT=development
ALLOWED_ORIGINS=http://localhost:5173
MAX_UPLOAD_SIZE_MB=10
```

### 3. Start Backend Server

```bash
cd AYUVerify
uvicorn backend.app.main:app --reload --port 8000
```

The API will be live at `http://localhost:8000`. Swagger docs at `/docs`.

> **Auto-seeded demo accounts** (all with password `Password123!`):
> - `collector@ayurverify.com` (COLLECTOR)
> - `wholesaler@ayurverify.com` (WHOLESALER)
> - `distributor@ayurverify.com` (DISTRIBUTOR)
> - `manufacturer@ayurverify.com` (MANUFACTURER)
> - `expert@ayurverify.com` (EXPERT)
> - `admin@ayurverify.com` (ADMIN)

### 4. Setup & Start Frontend

```bash
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`, proxied to the backend.

---

## 🧪 Running Tests

```bash
# From repository root (with venv active)
python -m pytest -q

# Verbose output
python -m pytest -vv
```

**44 backend tests · 100% pass rate** covering:
- Authentication (login, JWT validation, registration, admin escalation prevention)
- Role-based access control enforcement
- Batch lifecycle (creation, verification, transfer, custody)
- Complete Collector-to-Manufacturer lifecycle, rejection, Expert review, and concurrent transfer handling
- AI prediction pipeline (upload validation, extension whitelisting, size limits)
- Supply-chain transfer integrity (ordering, double-accept prevention)
- Model validation (Pydantic schemas, field constraints)
- Security utilities (password hashing, JWT lifecycle)

Frontend checks: `npm run build`, `npm run lint`, and `npm test` (3 tests).

---

## 🔐 Security Notes

- **No hardcoded secrets** — All secrets via environment variables
- **Admin self-registration blocked** — Returns 403 `ADMIN_REGISTRATION_RESTRICTED`
- **Upload validation** — MIME-type + extension whitelist + 10 MB size limit + OpenCV integrity check
- **Strict CORS** — Configurable `ALLOWED_ORIGINS` whitelist
- **Hashed passwords** — bcrypt with salt, never stored or returned in plaintext
- **Role enforcement** — Every protected endpoint validates JWT role server-side
- **`.env` gitignored** — No credentials committed

---

## 🌱 Supply Chain Flow

```
COLLECTOR
  → identifies crop image (YOLOv8 AI)
  → creates digital batch passport
  → transfers to WHOLESALER (pending acceptance)

WHOLESALER
  → physically checks the material, package weight, and seal
  → accepts or rejects the pending handoff with remarks
  → transfers to DISTRIBUTOR

DISTRIBUTOR
  → physically checks the material, package weight, and seal
  → accepts or rejects the pending handoff with remarks
  → transfers to MANUFACTURER

MANUFACTURER
  → physically checks the material, package weight, and seal
  → accepts final delivery and marks batch COMPLETED, or rejects it

EXPERT
  → reviews low-confidence, unsupported, or escalated batches
  → submits a remarked APPROVE / REJECT decision without changing custody

ADMIN
  → system oversight, user management, analytics
```

---

## 🤖 ML Model

YOLOv8n fine-tuned on medicinal plant imagery from the MPBD-18 dataset and custom Ayurvedic crop photographs.

**Currently supported classes:**
- `Aloevera` (Aloe barbadensis miller)
- `Amla` (Phyllanthus emblica)

**Model outputs per detection:**
- Bounding box coordinates (pixel + normalized)
- Confidence score
- Risk level: `LOW` (>70%) · `MEDIUM` (≤70%)

Training details: see [`train.md`](train.md)

---

## 📂 API Reference

Full interactive docs available at `http://localhost:8000/docs` (Swagger UI).

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/auth/register` | Register new participant | Public |
| POST | `/api/v1/auth/login` | Login and receive JWT | Public |
| GET | `/api/v1/auth/me` | Get current user profile | Required |
| POST | `/api/v1/predictions` | Upload image for AI identification | Required |
| GET | `/api/v1/predictions/history` | Get identification history | Required |
| POST | `/api/v1/batches` | Create digital batch passport | COLLECTOR |
| GET | `/api/v1/batches` | List user's batches | Required |
| GET | `/api/v1/batches/{id}` | Get batch detail + timeline | Required |
| POST | `/api/v1/batches/{id}/transfer` | Initiate supply chain handoff | Required |
| POST | `/api/v1/transfers/{id}/accept` | Accept incoming handoff | Required |
| POST | `/api/v1/transfers/{id}/reject` | Reject incoming handoff | Required |
| GET | `/api/v1/public/batches/{id}` | Public batch passport lookup | Public |
| GET | `/api/v1/expert/reviews` | List batches pending review | EXPERT/ADMIN |
| POST | `/api/v1/expert/reviews/{id}/decision` | Submit expert decision | EXPERT/ADMIN |
| GET | `/api/v1/admin/summary` | System metrics | ADMIN |
| GET | `/api/v1/admin/users` | All registered users | ADMIN |

---

## 📜 License

MIT License — See [LICENSE](LICENSE) for details.

---

*Built with ❤️ for the integrity of Ayurvedic medicine.*
