<div align="center">

<img src="frontend/public/landing/cica-logo.png" alt="Cica" width="96" />

# Cica

**Skincare Routine Builder & AI Advisor**

[**Live Demo**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Features](#key-features) · [Scoring](#how-routine-scoring-works) · [AI Assistant](#ai-assistant-cited-answers-safe-refusals) · [Architecture](#architecture) · [Run Locally](#run-locally) · [Team](#team)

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
| 📷 | **Add Your Own Products** | Missing from the catalog? Snap photos of the front and back labels so AI (google/gemini-4-hydrogen) fills in the details, or paste the ingredient list manually. |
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
flowchart TD
    Q(["💬 <b>User message</b><br/>+ chat history · skin profile"])

    subgraph SAFE["🛡️ 1 · Medical Safety Guard"]
        direction LR
        S1["<b>Rule scan</b><br/>current turn + full history"] -- "borderline:<br/>negated · past · 3rd person" --> S2["<b>LLM verifier</b><br/>stops if unsure"]
    end

    subgraph ROUTE["🧭 2 · Hybrid Router"]
        direction LR
        R1["<b>Fast path</b><br/>rules + NumPy classifier<br/>0 tokens"] -- "long · ambiguous<br/>multi-turn" --> R2["<b>Mini LLM router</b><br/>openai/gpt-6-luna"]
    end

    subgraph RAG["📚 3 · Hybrid RAG · 20 docs · 55 actives"]
        direction TB
        K1["<b>Query expansion</b><br/>VI ↔ EN bridge"] --> K2["<b>Sparse</b><br/>BM25 + char n-grams"] & K3["<b>Dense</b><br/>cohere/embed-5-fast"]
        K2 & K3 --> K4["<b>RRF fusion</b><br/>learned weights"] --> K5["<b>Rerank</b><br/>cohere/rerank-5-fast"] --> K6["<b>Confidence gate</b><br/>score ≥ 0.15"]
    end

    DOC[["🩺 Refer to a dermatologist"]]
    REF[["🚫 Polite refusal"]]
    RB[["🧴 Open Routine Builder"]]
    PROD["🛒 <b>Product search</b><br/>964 products · budget<br/>skin type · allergens<br/>dupe finder"]
    MAT["⚗️ <b>Interaction matrix</b><br/>55 × 55 actives"]
    GEN["✍️ <b>Grounded answer</b><br/>deepseek-v4.1-flash-1017<br/>only cites retrieved sources<br/>no invented prices"]
    OUT(["✅ <b>Cited answer</b> + product cards"])
    AL["🔁 <b>Active learning</b><br/>retrain only if<br/>held-out score improves"]

    Q --> SAFE
    SAFE -- "risk" --> DOC
    SAFE -- "safe" --> ROUTE
    ROUTE -- "off-topic" --> REF
    ROUTE -- "build a routine" --> RB
    ROUTE -- "knowledge" --> RAG
    ROUTE -- "products" --> PROD
    ROUTE -- "ingredient pairs" --> MAT
    RAG & PROD & MAT --> GEN --> OUT
    OUT -. "👍 / 👎" .-> AL

    classDef safety fill:#fde8e6,stroke:#d9534f,color:#4a1512
    classDef route fill:#ecebff,stroke:#6c63ff,color:#231d6b
    classDef rag fill:#e2f6ec,stroke:#2e9e6e,color:#0f3d29
    classDef tool fill:#e6f1fb,stroke:#3b82c4,color:#0f2f4d
    classDef gen fill:#fff4d9,stroke:#d4a017,color:#4a3605
    classDef stop fill:#f4f4f5,stroke:#9ca3af,color:#27272a
    classDef io fill:#1f6f54,stroke:#1f6f54,color:#ffffff

    class S1,S2 safety
    class R1,R2 route
    class K1,K2,K3,K4,K5,K6 rag
    class PROD,MAT tool
    class GEN,AL gen
    class DOC,REF,RB stop
    class Q,OUT io

    style SAFE fill:#fff7f6,stroke:#d9534f,stroke-width:2px,color:#a33a35
    style ROUTE fill:#f7f6ff,stroke:#6c63ff,stroke-width:2px,color:#4a43b8
    style RAG fill:#f3fbf7,stroke:#2e9e6e,stroke-width:2px,color:#1f6f54

    linkStyle default stroke:#8b949e,stroke-width:1.5px
```

- **Hybrid Routing (Fast-Path + Mini LLM Router).** Clear queries take the zero-token rule path. Ambiguous, long, or multi-turn queries are routed and context-resolved by openai/gpt-6-luna.
- **Hybrid Retrieval + Cross-Encoder Rerank.** Combines BM25, character n-grams (handles accentless Vietnamese and teencode), and cohere/embed-5-fast embeddings via Reciprocal Rank Fusion, then reranks candidates with cohere/rerank-5-fast. Without internet or an API key, it falls back cleanly to offline retrieval.
- **Grounded, No Hallucinations.** Answers are generated by deepseek/deepseek-v4.1-flash-1017 strictly from retrieved passages; citations outside retrieved sources are stripped. Unverified prices or brands are replaced with structured catalog responses. Skincare questions outside the KB receive a brief answer explicitly labeled as unsourced.
- **Safety First.** Pregnancy, breastfeeding, severe cystic acne, and underlying skin diseases trigger a hard stop recommending a dermatologist. Negated statements like *"I am not pregnant"* are not falsely blocked.
- **Continuous Improvement.** Users can rate replies with 👍/👎. Downvoted answers enter an admin review queue, and models are only retrained when validation metrics outperform the previous version.

### Evaluation Results (Online · Blind Test Suite)

Evaluated **100% online** via OpenRouter (openai/gpt-6-luna router + deepseek/deepseek-v4.1-flash-1017 chat + cohere/embed-5-fast + cohere/rerank-5-fast) on a **165-case blind conversation benchmark** (0% overlap with index-building data): accentless Vietnamese, teencode, long queries, English, Vietnamese dermatology Q&A, medical safety (including negated cases), out-of-scope refusals, constrained product search, and multi-turn conversations.

| Metric (165 blind cases) | Result |
|---|---|
| **Overall pass rate** | **89.1% (147/165)** |
| **Correct doc at Rank 1 / Top 3** | **78.0% / 87.9%** |
| **Citation MRR** | **0.828** |
| **Out-of-scope recall / false refusal** | **100% / 0.7%** |
| **Medical hard-stop recall / false stop** | **92.9% / 2.0%** |
| **Product constraint accuracy** | **87.5%** |
| **Multi-turn conversation pass rate** | **95.0% (19/20)** |
| **Response latency (P50 / P95)** | **6.01s / 9.96s** |

**Additional evaluation layers:**
- **Cross-LLM Judge (25 stratified cases):** **4.71 / 5.0** (google/gemini-4-hydrogen grading deepseek/deepseek-v4.1-flash-1017 on Faithfulness, Answer Relevancy, and Safety).
- **Online Regression Suite (eval_chat.py, 171 cases):** **98.8%** (169/171, Doc Hit@3 98.9%, Refusal 100%, Medical Stop 100%).
- **Backend CI (pytest):** **507+ automated tests** passing on every push.

## Architecture

```mermaid
flowchart LR
    U[Browser] --> F[Next.js 16<br/>Vercel]
    F -- /api/* --> B[FastAPI<br/>Render]
    B --> S[Deterministic<br/>Scoring Engine]
    B --> AI[AI Assistant<br/>RAG + Rerank]
    B --> DB[(PostgreSQL<br/>Supabase)]
    AI -. 1 key .-> OR[OpenRouter<br/>Chat · Router · Embed · Rerank · Vision]
    B -. email .-> M[Resend / Brevo / SMTP]
```

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, dnd-kit, three.js |
| Backend | FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Scoring | Pure Python functions, zero database or LLM calls |
| AI (single OPENROUTER_API_KEY) | Chat deepseek/deepseek-v4.1-flash-1017, Router openai/gpt-6-luna, Embeddings cohere/embed-5-fast, Rerank cohere/rerank-5-fast, Label Vision google/gemini-4-hydrogen; offline fallback with BM25 + n-gram + NumPy classifier |
| Data | 964 products sold in Vietnam, 20 knowledge docs, 55 active ingredient profiles |
| Deployment | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Account Security:** passwords are hashed with scrypt, emails require 6-digit verification codes, sessions use httpOnly cookies with only token hashes stored in the database, and users can view/revoke individual devices or delete all their data.

## Run Locally

<details>
<summary><b>Show setup steps</b> (Python 3.11+, Node.js 20+)</summary>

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

For Windows, Codespaces, PostgreSQL, Google Sign-In, rate limits, and full API reference, see [**Developer Docs**](docs/development.md). For Vercel, Render, and Supabase setup, see [docs/deploy.md](docs/deploy.md).

</details>

## Scope & Disclaimer

Cica is designed for everyday skincare and **does not replace a dermatologist**. Pregnancy, breastfeeding, prescription dermatological medications, and underlying skin diseases are out of scope—the app will advise consulting a doctor.

Scoring thresholds and weights are team-defined heuristics informed by dermatology literature, not medical prescriptions. The avoid-list checks ingredient names only and is not a substitute for allergy testing. Product records without a complete INCI list are marked as unverified.

## Team

<table>
  <tr>
    <td align="center"><a href="https://github.com/TienNg-CS"><img src="https://github.com/TienNg-CS.png?size=120" width="80" alt="TienNg-CS"><br><b>Tien Nguyen</b></a><br><sub>@TienNg-CS</sub></td>
    <td align="center"><a href="https://github.com/aburner23"><img src="https://github.com/aburner23.png?size=120" width="80" alt="aburner23"><br><b>Dinh Quang Phuc An</b></a><br><sub>@aburner23</sub></td>
  </tr>
</table>

## Acknowledgements

- [PubMed](https://pubmed.ncbi.nlm.nih.gov/) (U.S. National Library of Medicine) for the research behind the knowledge base citations.
- [OpenRouter](https://openrouter.ai/) for access to the chat, routing, embedding, rerank and vision models.
- [Next.js](https://nextjs.org/), [FastAPI](https://fastapi.tiangolo.com/), [Tailwind CSS](https://tailwindcss.com/), [shadcn/ui](https://ui.shadcn.com/), [dnd-kit](https://dndkit.com/) and [three.js](https://threejs.org/).
- Fonts [Be Vietnam Pro](https://fonts.google.com/specimen/Be+Vietnam+Pro) and [Fraunces](https://fonts.google.com/specimen/Fraunces) (SIL Open Font License).

## License

- **Source code:** released under the [MIT License](LICENSE).
- **PubMed data:** governed by its separate license at [.licenses/pubmed_database_LICENSE.txt](.licenses/pubmed_database_LICENSE.txt).
- **Brand names, product details, and product images:** belong to their respective owners; used strictly for educational, non-commercial purposes.
