<p align="right"><a href="README.md">Tiếng Việt</a> | <strong>English</strong></p>

<div align="center">

<img src="frontend/public/landing/cica-logo.png" alt="Cica" width="96" />

# Cica

**Build a skincare routine from products sold in Vietnam and see how well it suits your skin.**

[**Live Demo**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

</div>

---

## Key Features

| | Feature | What you can do |
|---|---|---|
| 🧪 | **Skin Quiz** | Answer a few questions about skin type, sensitivity, concerns, experience, budget, and ingredients to avoid. Saved as your skin profile. |
| 🧴 | **Routine Builder** | Search 964 products sold in Vietnam (accent-insensitive search), drag and drop into AM/PM routines, and reorder steps. Best-matching products rank first. |
| 📊 | **Instant Scoring** | Swap a product or update your profile and get an instant 0–100 score with reasons, warnings, and one-click fixes. |
| 🗓️ | **Skin Cycling Schedule** | Assign specific nights to each PM product. Conflicts are only flagged when two actives actually share a night, with a 4-night skin cycling template included. |
| 🔍 | **INCI Breakdown** | Click any product to inspect what each INCI ingredient does, its irritation level, and any matches against your avoid list. |
| 📷 | **Add Your Own Products** | Missing from the catalog? Snap photos of the front and back labels so AI fills in the details, or paste the ingredient list manually. |
| 💬 | **AI Assistant** | Ask skincare questions with cited sources, search products by price, skin type, or ingredients, and ask natural follow-ups like *"which one is under 200k?"*. |
| 🌐 | **Vietnamese / English** | Switch languages instantly from the navbar with no page reload. Supports light and dark themes. |

## How Routine Scoring Works

Scores are **not** guessed by AI. They are computed by a deterministic rule engine: the same profile and routine always produce the exact same score, and every deduction is traceable.

| Criterion | Weight | What it evaluates |
|---|---|---|
| Skin Fit | 25% | Texture vs. skin type; fragrance/drying alcohol for sensitive skin; comedogenic ingredients for oily/acne-prone skin |
| Irritation Load | 20% | Total irritation load per session compared to your tolerance threshold |
| Active Conflicts | 20% | Retinoid + AHA/BHA/BPO, Vitamin C + acids, duplicate strong actives |
| Completeness | 15% | Sunscreen in the morning, cleanser and moisturizer at night |
| Concern Coverage | 10% | Whether each skin concern (acne, dark spots, aging, etc.) has a matching active |
| Order & Structure | 5% | Layering order, morning retinoid usage, duplicate product categories |
| Budget | 5% | Total routine cost compared to your target budget |

Routines with a **critical risk** warning (e.g., containing a flagged allergen) are capped at 50–69. Routines with a **caution** warning are capped at 70–84. The *"Great fit"* tier is reserved for routines with zero warnings.

## AI Assistant: Cited Answers, Safe Refusals

```mermaid
flowchart LR
    Q[User Query] --> G{Medical Guard}
    G -- pregnancy, cystic acne,<br/>skin conditions --> D[Refer to Dermatologist]
    G -- safe --> R{Intent Router}
    R -- knowledge --> K[Search 20 KB Docs<br/>+ 55 Active Profiles]
    R -- product search --> P[Filter 964 Products<br/>by price, skin type, allergies]
    R -- out of scope --> X[Refuse]
    R -- routine request --> BR[Open Routine Builder<br/>with skin-type picks]
    K --> A[Cited Answer]
    P --> A
```

- **Hybrid Retrieval.** Combines BM25, character n-grams (handles accentless Vietnamese and teencode), and embeddings merged via Reciprocal Rank Fusion. Without internet or an API key, the assistant still falls back cleanly to the top retrieved passage.
- **Grounded, No Hallucinations.** Citations not present in retrieved passages are stripped. Unverified prices or brands are replaced with structured catalog responses. Skincare questions outside the KB receive a brief answer explicitly labeled as unsourced.
- **Safety First.** Pregnancy, breastfeeding, severe cystic acne, and underlying skin diseases trigger a hard stop recommending a dermatologist. Negated statements like *"I am not pregnant"* are not falsely blocked.
- **Continuous Improvement.** Users can rate replies with 👍/👎. Downvoted answers enter an admin review queue, and models are only retrained when validation metrics outperform the previous version.

### Evaluation Results

Evaluated in **online mode** (live LLM and embeddings) on a **165-case blind conversation benchmark** (0 overlap with index-building data) covering accentless Vietnamese, teencode, long queries, English, Vietnamese dermatology Q&A, medical safety (including negated cases), out-of-scope refusals, constrained product search, and multi-turn conversations.

| Metric (online mode, blind test set) | Result |
|---|---|
| Overall pass rate | 147 / 165 (89.1%) |
| Correct doc at Rank 1 / Top 3 | 78.0% / 87.9% |
| Citation MRR | 0.828 |
| Out-of-scope refusal recall / false refusal | 100% / 0.7% |
| Medical hard-stop recall / false stop | 92.9% / 2.0% |
| Product constraint accuracy | 87.5% |
| Multi-turn conversation pass rate | 95.0% |
| Response latency (P50 / P95) | 6.01s / 9.96s |

## Architecture

```mermaid
flowchart LR
    U[Browser] --> F[Next.js 16<br/>Vercel]
    F -- /api/* --> B[FastAPI<br/>Render]
    B --> S[Deterministic<br/>Scoring Engine]
    B --> AI[AI Assistant<br/>RAG]
    B --> DB[(PostgreSQL<br/>Supabase)]
    AI -. optional .-> OR[OpenRouter]
    B -. email .-> M[Resend / Brevo / SMTP]
```

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, dnd-kit, three.js |
| Backend | FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Scoring | Pure Python functions, zero database or LLM calls |
| AI | Hybrid RAG (BM25 + n-gram + embeddings, RRF), NumPy classifier, optional LLM via OpenRouter |
| Data | 964 products sold in Vietnam, 20 knowledge docs, 55 active ingredient profiles |
| Deployment | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Account Security:** passwords are hashed with `scrypt`, emails require 6-digit verification codes, sessions use `httpOnly` cookies with only token hashes stored in the database, and users can view/revoke individual devices or delete all their data.

## Run Locally

Requires Python 3.11+ and Node.js 20+. Docker is optional since the sample config defaults to SQLite.

```bash
git clone https://github.com/TienNg-CS/Group-Project-Intro-To-CS.git
```

**Backend** (terminal 1):

```bash
cd Group-Project-Intro-To-CS/backend
cp .env.example .env && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && alembic upgrade head && python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

**Frontend** (terminal 2):

```bash
cd Group-Project-Intro-To-CS/frontend && npm install && npm run dev
```

Open http://localhost:3000 and create an account. When email is not configured, verification codes are printed to the backend terminal.

For Windows, Codespaces, PostgreSQL, Google Sign-In, AI label reading, and full API reference, see [**Developer Docs**](docs/development.md). For Vercel, Render, and Supabase setup, see [docs/deploy.md](docs/deploy.md).

## Scope & Disclaimer

Cica is designed for everyday skincare and **does not replace a dermatologist**. Pregnancy, breastfeeding, prescription dermatological medications, and underlying skin diseases are out of scope—the app will advise consulting a doctor.

Scoring thresholds and weights are team-defined heuristics informed by dermatology literature, not medical prescriptions. The avoid-list checks ingredient names only and is not a substitute for allergy testing. Product records without a complete INCI list are marked as unverified.

## Team

Group project for *Introduction to Computer Science*.

## License

- **Source code:** released under the [MIT License](LICENSE).
- **PubMed data:** governed by its separate license at [.licenses/pubmed_database_LICENSE.txt](.licenses/pubmed_database_LICENSE.txt).
- **Brand names, product details, and product images:** belong to their respective owners; used strictly for educational, non-commercial purposes.
