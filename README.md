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
      Drag products into your AM and PM routines and get an instant 0–100 score, with a reason for every point gained or lost. Strong actives are spread across a weekly skin-cycling schedule, and conflicts can be fixed in one click.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/products-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/products-light.webp">
        <img src="docs/images/products-light.webp" alt="964-Product Catalog and Skin Quiz" width="100%">
      </picture>
      <br><br>
      <b>964-Product Catalog &amp; Skin Quiz</b><br>
      Take a short quiz to set your skin type, sensitivity, concerns, budget and ingredients to avoid. Then browse 964 products sold in Vietnam, ranked by how well each one fits you. Search works with or without Vietnamese accents.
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
      See what every ingredient does, how irritating it is, and whether it is on your avoid list. Missing a product? Photograph the front and back of the label and AI (<code>google/gemini-4-hydrogen</code>) adds it for you.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/ai-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/ai-light.webp">
        <img src="docs/images/ai-light.webp" alt="Cited AI Assistant" width="100%">
      </picture>
      <br><br>
      <b>Cited AI Assistant</b><br>
      Get skincare answers with their sources attached, find products by price, skin type or ingredient, and ask follow-ups the way you would ask a friend, like <i>"which one is under 200k?"</i>.
    </td>
  </tr>
</table>

## How Routine Scoring Works

<p align="center"><img src="docs/images/scoring.gif" alt="Adding a sunscreen and splitting irritating products across nights raises the routine score from 52 to 77" width="100%" /></p>

Scores are **not** guessed by AI. A rule engine computes them, so the same profile and routine always get the same score, and every deduction comes with its reason.

| Criterion | Weight | What it evaluates |
|---|---|---|
| Skin Fit | 25% | Texture vs. skin type; fragrance/drying alcohol for sensitive skin; comedogenic ingredients for oily/acne-prone skin |
| Irritation Load | 20% | Total irritation load per session compared to your tolerance threshold |
| Active Conflicts | 20% | Retinoid + AHA/BHA/BPO, Vitamin C + acids, duplicate strong actives |
| Completeness | 15% | Sunscreen in the morning, cleanser and moisturizer at night |
| Concern Coverage | 10% | Whether each skin concern (acne, dark spots, aging, etc.) has a matching active |
| Order & Structure | 5% | Layering order, morning retinoid usage, duplicate product categories |
| Budget | 5% | Total routine cost compared to your target budget |

Warnings limit how high a routine can score. A routine with a **critical** issue, such as an ingredient on your avoid list, scores at most 69. One with a **caution** scores at most 84. Only routines with no warnings can reach *"Great fit"* (85+). Going slightly over budget only lowers the Budget criterion, but a routine that costs more than 25% over your budget is held to 84 as well.

## AI Assistant: Cited Answers, Safe Refusals

Ask in Vietnamese or English. Every message is first checked for medical risk. Cica then answers from a curated knowledge base with the sources attached, or searches the product catalog.

<p align="center"><img src="docs/images/ai-assistant.gif" alt="Cica answering a skincare question with citations, recommending cleansers from the catalog, and stopping a pregnancy question with a medical referral" width="100%" /></p>

- **Fast, two-step routing.** Clear questions are routed by rules and a small classifier, with no LLM call. Ambiguous, long or follow-up questions go to a small LLM router (`openai/gpt-6-luna`), which also works out what "it" or "that one" refers to.
- **Hybrid retrieval with reranking.** Keyword search (BM25), character n-grams (for Vietnamese typed without accents, and teencode) and embeddings (`cohere/embed-5-fast`) are merged with Reciprocal Rank Fusion, then reranked by `cohere/rerank-5-fast`. With no internet or API key, it falls back to offline search.
- **Grounded answers.** `deepseek/deepseek-v4.1-flash-1017` writes answers only from the retrieved passages, and any citation that points outside them is removed. If a product answer names a price or brand that is not in the catalog, it is thrown away and replaced with a reply built directly from catalog data. Skincare questions the knowledge base does not cover get a short answer clearly marked as unsourced.
- **Safety first.** Pregnancy, breastfeeding, severe cystic acne and skin diseases stop the conversation with advice to see a dermatologist. Negations such as *"I am not pregnant"* do not trigger the stop.
- **Learns from feedback.** Users rate replies with 👍 or 👎. Downvoted answers go to an admin review queue, and a retrained model replaces the current one only if it scores better on held-out test data.

<details>
<summary><b>Show the pipeline diagram</b></summary>

<p align="center"><img src="docs/images/ai-pipeline.png" alt="Cica AI pipeline: medical safety check, intent routing, then hybrid retrieval or the product catalog, then grounded generation with citations" width="100%" /></p>

</details>

### Evaluation Results (Online · Blind Test Suite)

All tests ran online through OpenRouter, with the same models as production: `openai/gpt-6-luna` (router), `deepseek/deepseek-v4.1-flash-1017` (chat), `cohere/embed-5-fast` and `cohere/rerank-5-fast`. The benchmark has **165 blind conversations** that share nothing with the data used to build the index. It covers Vietnamese without accents, teencode, long questions, English, Vietnamese dermatology Q&A, medical safety (including negations), out-of-scope questions, product search with constraints, and multi-turn conversations.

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
- **Cross-LLM judge (25 stratified cases):** **4.71 / 5.0**. A different model (`google/gemini-4-hydrogen`) graded the chat model's answers on faithfulness, relevance and safety.
- **Online regression suite (`eval_chat.py`, 171 cases):** **98.8%** (169/171). Correct document in the top 3: 98.9%; refusals: 100%; medical stops: 100%.
- **Backend CI (pytest):** **507+ automated tests** run on every push.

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
| AI (one `OPENROUTER_API_KEY`) | Chat `deepseek/deepseek-v4.1-flash-1017`, router `openai/gpt-6-luna`, embeddings `cohere/embed-5-fast`, rerank `cohere/rerank-5-fast`, label scan `google/gemini-4-hydrogen`. Offline fallback: BM25, n-grams and a NumPy classifier |
| Data | 964 products sold in Vietnam, 20 knowledge base documents, 55 active ingredient profiles |
| Deployment | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Account security:** passwords are hashed with scrypt, and new emails are confirmed with a 6-digit code. Sessions live in httpOnly cookies, and the database stores only a hash of each token. Users can see their signed-in devices, sign any of them out, or delete all their data.

## Run Locally

<details>
<summary><b>Show setup steps</b> (Python 3.11+, Node.js 20+)</summary>

Docker is not needed: the sample config uses SQLite.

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

For Windows, Codespaces, PostgreSQL, Google Sign-In, rate limits and the full API reference, see the [**Developer Docs**](docs/development.md). For Vercel, Render and Supabase setup, see the [Deployment Guide](docs/deploy.md).

</details>

## Scope & Disclaimer

Cica is made for everyday skincare and **does not replace a dermatologist**. Pregnancy, breastfeeding, prescription skin medication and skin diseases are out of scope; in those cases the app tells you to see a doctor.

The scoring weights and thresholds were set by our team based on dermatology literature; they are not medical advice. The avoid list only matches ingredient names and does not replace an allergy test. Products without a complete ingredient (INCI) list are marked as unverified.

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
