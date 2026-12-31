<div align="center">

<img src="docs/images/banner.gif" alt="Cica, skincare routine builder and AI advisor" width="100%" />

**Skincare Routine Builder & AI Advisor**

[**Live Demo**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Features](#key-features) · [Scoring](#how-routine-scoring-works) · [AI Assistant](#ai-assistant-cited-answers-safe-refusals) · [Architecture](#architecture) · [Run Locally](#run-locally) · [Team](#team)

</div>

---

Cica helps you build a skincare routine that suits your skin. Tell it your skin type, concerns and budget, then pick products from a catalog of 964 products sold in Vietnam. Cica scores your routine from 0 to 100, explains every point it takes off, and shows you how to fix it. For questions, its AI advisor answers from a knowledge base built on PubMed research, shows its sources, and tells you when it is time to see a dermatologist.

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

Ask in Vietnamese or English. Every message is first checked for medical risk. Then Cica either answers from its knowledge base, with the sources attached, or searches the product catalog for you.

<p align="center"><img src="docs/images/ai-assistant.gif" alt="Cica answering a skincare question with citations, recommending cleansers from the catalog, and stopping a pregnancy question with a medical referral" width="100%" /></p>

- **Answers you can check.** Answers come from a knowledge base of 20 documents built on PubMed research, and answers cite their sources inline. Citations that don't match a retrieved source are removed before you see the reply. If the knowledge base doesn't cover a question, the short answer you get is clearly marked as unsourced.
- **Product picks from real data.** Ask for *"a fragrance-free cleanser for oily skin under 300k"* and Cica searches the catalog with your skin profile in mind. Prices and brands always come from the catalog: if the AI names one that isn't there, its reply is replaced with one built from catalog data.
- **Knows when to stop.** Pregnancy, breastfeeding, severe cystic acne and skin diseases end the conversation with advice to see a dermatologist. Saying *"I'm not pregnant"* does not trigger it.
- **Understands how people type.** Vietnamese without accents, teencode, English and follow-ups like *"which one is under 200k?"* all work.
- **Fast, even offline.** Clear questions are handled by rules and a small classifier, with no LLM call. Only ambiguous or follow-up questions go to an LLM router. Without internet or an API key, search falls back to an offline index.
- **Gets better with feedback.** Users rate replies with 👍 or 👎. Downvoted answers go to an admin review queue, and a retrained model replaces the current one only if it scores better on held-out test data.

<details>
<summary><b>Show the pipeline diagram</b></summary>

<p align="center"><img src="docs/images/ai-pipeline.png" alt="Cica AI pipeline: medical safety check, intent routing, then hybrid retrieval or the product catalog, then grounded generation with citations" width="100%" /></p>

Retrieval combines keyword search (BM25), character n-grams and embeddings with Reciprocal Rank Fusion, then a cross-encoder reranks the results.

</details>

### How Well It Works

We tested the assistant online, with the same models as production, on **165 blind conversations** that share nothing with the data used to build the index. They cover Vietnamese without accents, teencode, long questions, English, dermatology Q&A, medical safety (including negations), off-topic questions, product search with constraints, and multi-turn conversations.

| Metric | Result | What it means |
|---|---|---|
| **Overall pass rate** | **89.1%** (147/165) | Test conversations that passed |
| Right source ranked 1st / in top 3 | 78.0% / 87.9% | How often search finds the right document |
| Citation MRR | 0.828 | 1.0 would mean the right source is always cited first |
| Off-topic refusal / false refusal | 100% / 0.7% | Off-topic questions declined / skincare questions wrongly declined |
| Medical stop / false stop | 92.9% / 2.0% | Risky cases stopped / safe cases wrongly stopped |
| Product constraint accuracy | 87.5% | Picks that respect budget, skin type and ingredient limits |
| Multi-turn pass rate | 95.0% (19/20) | Follow-up conversations handled correctly |
| Response time (median / 95th percentile) | 6.01 s / 9.96 s | Typical reply / slowest 5% of replies |

We also checked:

- **A second AI as judge:** a different model (`google/gemini-4-hydrogen`) graded 25 stratified answers on faithfulness, relevance and safety, and gave **4.71 / 5**.
- **Regression suite** (`eval_chat.py`, 171 cases): **98.8%** passed (169/171), with the right document in the top 3 for 98.9%, and every refusal and medical stop correct.
- **Backend tests:** **507+ pytest tests** run on every push.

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
git clone https://github.com/TienNg-CS/Cica.git
```

**Backend** (terminal 1):

```bash
cd Cica/backend
cp .env.example .env && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && alembic upgrade head && python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

**Frontend** (terminal 2):

```bash
cd Cica/frontend && npm install && npm run dev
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
