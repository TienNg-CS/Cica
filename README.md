<div align="center">

<img src="docs/images/banner.gif" alt="Cica, skincare routine builder and AI advisor" width="100%" />

**Skincare Routine Builder & AI Advisor**

Build a skincare routine from products sold in Vietnam, see a clear score for it, and ask an AI that cites its sources.

[**Live Demo**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml)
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
      Drag products into your morning and evening routines and get a 0–100 score, with a reason for every point. Strong actives are spread across the week, and clashing products can be fixed in one click.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/products-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/products-light.webp">
        <img src="docs/images/products-light.webp" alt="964-Product Catalog and Skin Quiz" width="100%">
      </picture>
      <br><br>
      <b>964-Product Catalog &amp; Skin Quiz</b><br>
      A short quiz records your skin type, concerns, budget and ingredients to avoid. Browse 964 products sold in Vietnam, ranked by how well each one fits you. Search works with or without Vietnamese accents.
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
      See what each ingredient does, how irritating it is, and whether it is on your avoid list. Product not listed? Take photos of the front and back of the label, and AI adds it for you.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/ai-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/ai-light.webp">
        <img src="docs/images/ai-light.webp" alt="Cited AI Assistant" width="100%">
      </picture>
      <br><br>
      <b>Cited AI Assistant</b><br>
      Ask skincare questions and get answers with their sources. Find products by price, skin type or ingredient, and follow up naturally, like <i>"which one is under 200k?"</i>.
    </td>
  </tr>
</table>

## How Routine Scoring Works

<p align="center"><img src="docs/images/scoring.gif" alt="Adding a sunscreen and splitting irritating products across nights raises the routine score from 52 to 77" width="100%" /></p>

The score comes from fixed rules, **not** from AI. The same profile and routine always get the same score, and every point lost comes with a reason.

| Criterion | Weight | What it evaluates |
|---|---|---|
| Skin Fit | 25% | Texture vs. skin type; fragrance/drying alcohol for sensitive skin; comedogenic ingredients for oily/acne-prone skin |
| Irritation Load | 20% | Total irritation load per session compared to your tolerance threshold |
| Active Conflicts | 20% | Retinoid + AHA/BHA/BPO, Vitamin C + acids, duplicate strong actives |
| Completeness | 15% | Sunscreen in the morning, cleanser and moisturizer at night |
| Concern Coverage | 10% | Whether each skin concern (acne, dark spots, aging, etc.) has a matching active |
| Order & Structure | 5% | Layering order, morning retinoid usage, duplicate product categories |
| Budget | 5% | Total routine cost compared to your target budget |

Warnings also cap the score. A **critical** issue, such as an ingredient on your avoid list, keeps the routine at 69 or below. A **caution** keeps it at 84 or below, and so does going more than 25% over budget. Only a routine with no warnings can reach *"Great fit"* (85+).

## AI Assistant: Cited Answers, Safe Refusals

Ask in Vietnamese or English. Cica checks every message for medical risk first. It then answers from a knowledge base of 20 curated documents, with sources, or searches the product catalog.

<p align="center"><img src="docs/images/ai-assistant.gif" alt="Cica answering a skincare question with citations, recommending cleansers from the catalog, and stopping a pregnancy question with a medical referral" width="100%" /></p>

- **Safety first.** Questions about pregnancy, breastfeeding, severe cystic acne or skin diseases get a referral to a dermatologist instead of advice. *"I'm not pregnant"* does not trigger it.
- **Answers from sources, not from memory.** The AI may only use the passages it retrieved, and citations to anything else are removed. Product prices and brands must match the catalog.
- **Understands how people type.** Search handles Vietnamese without accents, teencode and English. Follow-ups like *"which one is cheaper?"* keep the context of the conversation.
- **Fast when it can be.** Simple questions are routed by rules, without calling a language model. Without an internet connection or API key, Cica still answers from offline search.
- **Learns from feedback.** Replies rated 👎 go to a review queue. A retrained model is used only if it beats the current one on held-out tests.

<details>
<summary><b>Show the pipeline diagram</b></summary>

<p align="center"><img src="docs/images/ai-pipeline.png" alt="Cica AI pipeline: medical safety check, intent routing, then hybrid retrieval or the product catalog, then grounded generation with citations" width="100%" /></p>

</details>

### How Well It Works

We tested the assistant online, with the same models as the live site, on **165 conversations it had never seen**. They cover Vietnamese with and without accents, teencode, English, medical safety, off-topic questions, product search and multi-turn chats.

| What we measured | Result |
|---|---|
| Conversations passed | **89.1%** (147/165) |
| Right source ranked 1st / in the top 3 | **78.0% / 87.9%** |
| Citation MRR (1.0 = right source always first) | **0.828** |
| Off-topic questions refused / normal questions wrongly refused | **100% / 0.7%** |
| Medical cases stopped / safe cases wrongly stopped | **92.9% / 2.0%** |
| Product picks that meet every filter (budget, skin type…) | **87.5%** |
| Multi-turn conversations passed | **95.0%** (19/20) |
| Response time, median / 95th percentile | **6.01 s / 9.96 s** |

Other checks:
- **Graded by a second AI:** **4.71 / 5** on 25 sample answers, for faithfulness to sources, relevance and safety.
- **Regression suite** (`eval_chat.py`, 171 cases): **98.8%** passed (169/171), with 100% of refusals and medical stops correct.
- **Automated tests:** 507+ backend tests run on every push.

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
