<div align="center">

<img src="docs/images/banner.gif" alt="Cica, skincare routine builder and AI advisor" width="100%" />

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

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/builder-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/builder-light.webp">
        <img src="docs/images/builder-light.webp" alt="Routine Builder and Instant Scoring" width="100%">
      </picture>
      <br><br>
      <b>Routine Builder, Instant Scoring &amp; Skin Cycling</b><br>
      Drag and drop products into AM/PM routines and get an instant 0–100 score with traceable reasons, 4-night skin cycling schedules, and one-click conflict fixes.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/products-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/products-light.webp">
        <img src="docs/images/products-light.webp" alt="964-Product Catalog and Skin Quiz" width="100%">
      </picture>
      <br><br>
      <b>964-Product Catalog &amp; Skin Quiz</b><br>
      Build your skin profile (type, sensitivity, concerns, budget, allergens) and search 964 products sold in Vietnam with accent-insensitive search and best-fit ranking.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/inci-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/inci-light.webp">
        <img src="docs/images/inci-light.webp" alt="INCI Breakdown and AI Label Scan" width="100%">
      </picture>
      <br><br>
      <b>INCI Breakdown &amp; AI Label Scan</b><br>
      Inspect every ingredient's role, irritation level, and avoid-list flags or snap front and back photos so AI (google/gemini-4-hydrogen) adds your own product.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/ai-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/ai-light.webp">
        <img src="docs/images/ai-light.webp" alt="Cited AI Assistant" width="100%">
      </picture>
      <br><br>
      <b>Cited AI Assistant</b><br>
      Ask skincare questions with cited sources, filter products by price, skin type, or ingredients, and ask natural follow-ups like <i>"which one is under 200k?"</i>.
    </td>
  </tr>
</table>

## How Routine Scoring Works

<p align="center"><img src="docs/images/scoring.gif" alt="Adding a sunscreen and splitting irritating products across nights raises the routine score from 52 to 77" width="100%" /></p>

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

Ask skincare questions in Vietnamese or English. Every answer is checked for medical risk first, then answered from a curated knowledge base with its sources attached, or from the live product catalog.

<p align="center"><img src="docs/images/ai-assistant.gif" alt="Cica answering a skincare question with citations, recommending cleansers from the catalog, and stopping a pregnancy question with a medical referral" width="100%" /></p>

- **Hybrid Routing (Fast-Path + Mini LLM Router).** Clear queries take the zero-token rule path. Ambiguous, long, or multi-turn queries are routed and context-resolved by openai/gpt-6-luna.
- **Hybrid Retrieval + Cross-Encoder Rerank.** Combines BM25, character n-grams (handles accentless Vietnamese and teencode), and cohere/embed-5-fast embeddings via Reciprocal Rank Fusion, then reranks candidates with cohere/rerank-5-fast. Without internet or an API key, it falls back cleanly to offline retrieval.
- **Grounded, No Hallucinations.** Answers are generated by deepseek/deepseek-v4.1-flash-1017 strictly from retrieved passages; citations outside retrieved sources are stripped. Unverified prices or brands are replaced with structured catalog responses. Skincare questions outside the KB receive a brief answer explicitly labeled as unsourced.
- **Safety First.** Pregnancy, breastfeeding, severe cystic acne, and underlying skin diseases trigger a hard stop recommending a dermatologist. Negated statements like *"I am not pregnant"* are not falsely blocked.
- **Continuous Improvement.** Users can rate replies with 👍/👎. Downvoted answers enter an admin review queue, and models are only retrained when validation metrics outperform the previous version.

<details>
<summary><b>Show the pipeline diagram</b></summary>

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "-apple-system, BlinkMacSystemFont, Segoe UI, Noto Sans, Helvetica, Arial, sans-serif", "fontSize": "14px", "primaryColor": "#ffffff", "primaryBorderColor": "#cbd5e1", "primaryTextColor": "#0f172a", "lineColor": "#94a3b8", "clusterBkg": "#f8fafc", "clusterBorder": "#cbd5e1", "edgeLabelBackground": "#f1f5f9", "tertiaryTextColor": "#475569"}, "flowchart": {"curve": "basis", "nodeSpacing": 28, "rankSpacing": 40, "padding": 14}}}%%
flowchart TD
    IN(["<b>User message</b><br/>chat history · skin profile"])

    subgraph L1["LAYER 1: MEDICAL SAFETY"]
        direction LR
        G1("<b>Rule-based guard</b><br/>scans the full conversation") -->|borderline| G2("<b>LLM verifier</b><br/>fail-safe: stops if unsure")
    end

    subgraph L2["LAYER 2: INTENT ROUTING"]
        direction LR
        R1("<b>Fast path</b><br/>rules + NumPy classifier") -->|complex · multi-turn| R2("<b>LLM router</b><br/>gpt-6-luna")
    end

    subgraph L3["LAYER 3: HYBRID RETRIEVAL"]
        direction TB
        K1("<b>Query expansion</b><br/>VI ↔ EN synonyms") --> K2("<b>Sparse + dense search</b><br/>BM25 · n-grams · embeddings")
        K2 --> K3("<b>RRF fusion</b><br/>learned weights") --> K4("<b>Cross-encoder rerank</b><br/>rerank-5-fast · gate ≥ 0.15")
    end

    T1("<b>Product catalog</b><br/>964 products · budget<br/>skin type · allergens")
    T2("<b>Interaction matrix</b><br/>55 × 55 actives")

    subgraph L4["LAYER 4: GROUNDED GENERATION"]
        direction LR
        A1("<b>Answer synthesis</b><br/>deepseek-v4.1-flash") --> A2("<b>Citation check</b><br/>only retrieved sources")
    end

    OUT(["<b>Cited answer</b> + product cards"])
    FB("<b>Active learning</b><br/>user ratings → gated retrain")

    X1["Refer to a dermatologist"]
    X2["Out-of-scope refusal"]
    X3["Open Routine Builder"]

    IN --> L1
    L1 -->|risk confirmed| X1
    L1 -->|safe| L2
    L2 -->|off-topic| X2
    L2 -->|routine request| X3
    L2 -->|knowledge| L3
    L2 -->|products| T1
    L2 -->|ingredient pairs| T2
    L3 --> L4
    T1 --> L4
    T2 --> L4
    L4 --> OUT
    OUT -.-> FB

    classDef term fill:#f1f5f9,stroke:#94a3b8,stroke-dasharray:4 3,color:#334155
    classDef io fill:#1f6f54,stroke:#1f6f54,color:#ffffff
    classDef tool fill:#ffffff,stroke:#1f6f54,stroke-width:1.5px,color:#0f172a
    classDef soft fill:#ffffff,stroke:#cbd5e1,color:#475569
    class X1,X2,X3 term
    class IN,OUT io
    class T1,T2 tool
    class FB soft

    style L1 fill:#fef6f5,stroke:#e0a39d,color:#9b2c2c
    style L2 fill:#f6f7fb,stroke:#b4bcd0,color:#334155
    style L3 fill:#f2f8f5,stroke:#9cc9b3,color:#1f6f54
    style L4 fill:#f6f7fb,stroke:#b4bcd0,color:#334155
```

</details>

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

Cica is designed for everyday skincare and **does not replace a dermatologist**. Pregnancy, breastfeeding, prescription dermatological medications, and underlying skin diseases are out of scope; the app will advise consulting a doctor.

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
