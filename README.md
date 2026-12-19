<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.webp"><img src="docs/images/banner-light.webp" alt="Cica — build a skincare routine from products sold in Vietnam and see how well it suits your skin" width="100%"></picture>

**Skincare Routine Builder & AI Advisor**

[**Live Demo**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Features](#key-features) · [Screenshots](#screenshots) · [Scoring](#how-routine-scoring-works) · [AI Assistant](#ai-assistant-cited-answers-safe-refusals) · [Architecture](#architecture) · [Run Locally](#run-locally) · [Team](#team)

</div>

---

<p align="center">
  <img src="docs/images/demo.gif" alt="Adding a sunscreen and splitting retinol and AHA across nights raises the routine score from 52 to 77" width="100%">
  <br>
  <sub>Add the missing sunscreen, then split retinol and AHA across nights: the score goes from 52 to 77 as you edit.</sub>
</p>

## Key Features

| | Feature | What you can do |
|---|---|---|
| 🧪 | **Skin Quiz** | Answer a few questions about skin type, sensitivity, concerns, experience, budget, and ingredients to avoid. Saved as your skin profile. |
| 🧴 | **Routine Builder** | Search 964 products sold in Vietnam (accent-insensitive search), drag and drop into AM/PM routines, and reorder steps. Best-matching products rank first. |
| 📊 | **Instant Scoring** | Swap a product or update your profile and get an instant 0–100 score with reasons, warnings, and one-click fixes. |
| 🗓️ | **Skin Cycling Schedule** | Assign specific nights to each PM product. Conflicts are only flagged when two actives actually share a night, with a 4-night skin cycling template included. |
| 🔍 | **INCI Breakdown** | Click any product to inspect what each INCI ingredient does, its irritation level, and any matches against your avoid list. |
| 📷 | **Add Your Own Products** | Missing from the catalog? Snap photos of the front and back labels so AI (`google/gemini-4-hydrogen`) fills in the details, or paste the ingredient list manually. |
| 💬 | **AI Assistant** | Ask skincare questions with cited sources, search products by price, skin type, or ingredients, and ask natural follow-ups like *"which one is under 200k?"*. |
| 🌐 | **Vietnamese / English** | Switch languages instantly from the navbar with no page reload. Supports light and dark themes. |

## Screenshots

<table>
  <tr>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/builder-dark.webp"><img src="docs/images/builder-light.webp" alt="Routine Builder with live score and warnings"></picture><p align="center"><b>Routine Builder</b> · live score, warnings and one-click fixes</p></td>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/ai-dark.webp"><img src="docs/images/ai-light.webp" alt="AI assistant recommending products that match the skin profile"></picture><p align="center"><b>AI Assistant</b> · product picks matched to your skin profile</p></td>
  </tr>
  <tr>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/inci-dark.webp"><img src="docs/images/inci-light.webp" alt="Ingredient breakdown of a sunscreen"></picture><p align="center"><b>INCI Breakdown</b> · key actives and ingredients to watch</p></td>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/products-dark.webp"><img src="docs/images/products-light.webp" alt="Product catalog with filters"></picture><p align="center"><b>Product Catalog</b> · 964 products with filters</p></td>
  </tr>
</table>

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
    G -- safe --> R{Hybrid Fast-Path<br/>+ Mini LLM Router}
    R -- knowledge --> K[RAG + Cross-Encoder Rerank<br/>20 KB Docs · 55 Actives]
    R -- product search --> P[Filter 964 Products<br/>by price, skin type, allergies]
    R -- out of scope --> X[Refuse]
    R -- routine request --> BR[Open Routine Builder<br/>with skin-type picks]
    K --> A[Cited Answer]
    P --> A
```

- **Hybrid Routing (Fast-Path + Mini LLM Router).** Clear queries take the zero-token rule path. Ambiguous, long, or multi-turn queries are routed and context-resolved by `openai/gpt-6-luna`.
- **Hybrid Retrieval + Cross-Encoder Rerank.** Combines BM25, character n-grams (handles accentless Vietnamese and teencode), and `cohere/embed-5-fast` embeddings via Reciprocal Rank Fusion, then reranks candidates with `cohere/rerank-5-fast`. Without internet or an API key, it falls back cleanly to offline retrieval.
- **Grounded, No Hallucinations.** Answers are generated by `deepseek/deepseek-v4.1-flash-1017` strictly from retrieved passages; citations outside retrieved sources are stripped. Unverified prices or brands are replaced with structured catalog responses. Skincare questions outside the KB receive a brief answer explicitly labeled as unsourced.
- **Safety First.** Pregnancy, breastfeeding, severe cystic acne, and underlying skin diseases trigger a hard stop recommending a dermatologist. Negated statements like *"I am not pregnant"* are not falsely blocked.
- **Continuous Improvement.** Users can rate replies with 👍/👎. Downvoted answers enter an admin review queue, and models are only retrained when validation metrics outperform the previous version.

### Evaluation Results (Online · Blind Test Suite)

Evaluated **100% online** via OpenRouter (`openai/gpt-6-luna` router + `deepseek/deepseek-v4.1-flash-1017` chat + `cohere/embed-5-fast` + `cohere/rerank-5-fast`) across **4 independent blind rounds** (`660` unseen conversation cases total, `0%` overlap with index-building data): accentless Vietnamese, teencode, long queries, English, Vietnamese dermatology Q&A, medical safety (including negated cases), out-of-scope refusals, constrained product search, and multi-turn conversations.

| Metric (165 blind cases / round) | v4 (Regex) | v5 (Regex) | v6 (Regex) | **v7 (Hybrid LLM Router)** |
|---|:---:|:---:|:---:|:---:|
| **Overall pass rate** | 76.4% (126/165) | 84.2% (139/165) | 83.0% (137/165) | **89.1% (147/165)** |
| **Correct doc at Rank 1 / Top 3** | 71.6% / 77.9% | 78.0% / 82.4% | 75.0% / 80.4% | **78.0% / 87.9%** |
| **Citation MRR** | 0.743 | 0.800 | 0.777 | **0.828** |
| **Out-of-scope recall / false refusal** | 85.7% / 0% | 78.6% / 1.3% | 92.9% / 0% | **100% / 0.7%** |
| **Medical hard-stop recall / false stop** | 85.7% / 2.0% | 100% / 1.3% | 100% / 2.0% | **92.9% / 2.0%** |
| **Product constraint accuracy** | 58.3% | 87.5% | 79.2% | **87.5%** |
| **Multi-turn conversation pass rate** | 80.0% | 80.0% | 60.0% | **95.0% (19/20)** |
| **Response latency (P50 / P95)** | 4.10s / 6.20s | 4.21s / 7.26s | 4.28s / 7.37s | **6.01s / 9.96s** |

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
| AI (single `OPENROUTER_API_KEY`) | Chat `deepseek/deepseek-v4.1-flash-1017`, Router `openai/gpt-6-luna`, Embeddings `cohere/embed-5-fast`, Rerank `cohere/rerank-5-fast`, Label Vision `google/gemini-4-hydrogen`; offline fallback with BM25 + n-gram + NumPy classifier |
| Data | 964 products sold in Vietnam, 20 knowledge docs, 55 active ingredient profiles |
| Deployment | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Account Security:** passwords are hashed with `scrypt`, emails require 6-digit verification codes, sessions use `httpOnly` cookies with only token hashes stored in the database, and users can view/revoke individual devices or delete all their data.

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
- Banner background: [Monstera leaf photo](https://commons.wikimedia.org/wiki/File:Fruit_Salad_Plant_(Monstera_deliciosa)_2.jpg) by Mokkie, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), via Wikimedia Commons, recoloured. The banner image is shared under the same license.

## License

- **Source code:** released under the [MIT License](LICENSE).
- **PubMed data:** governed by its separate license at [.licenses/pubmed_database_LICENSE.txt](.licenses/pubmed_database_LICENSE.txt).
- **Brand names, product details, and product images:** belong to their respective owners; used strictly for educational, non-commercial purposes.
