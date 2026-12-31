<div align="center">

<img src="docs/images/banner.gif" alt="Cica, skincare routine builder and AI advisor" width="100%" />

**Build a skincare routine that fits your skin, and know why it works.**

[**Try Cica**](https://cicalab.skin/) · [Developer Docs](docs/development.md) · [Deployment Guide](docs/deploy.md)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
[![backend](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Cica/actions/workflows/backend.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Features](#what-cica-does) · [Scoring](#every-routine-gets-a-score) · [AI Advisor](#ask-cica-anything) · [Tech Stack](#under-the-hood) · [Run Locally](#run-it-yourself) · [Team](#team)

</div>

---

Most people put a skincare routine together from ads, friends and a lot of guesswork. Products clash, strong actives pile up on the same night, and it is hard to tell what is actually working.

Cica takes the guesswork out. You tell it about your skin, pick products from a catalog of 964 products sold in Vietnam, and it scores your routine from 0 to 100. Every point it takes off comes with a reason and a way to fix it. When you have a question, Cica's AI advisor answers from research it can cite, and tells you plainly when a question belongs with a dermatologist instead.

## What Cica Does

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/builder-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/builder-light.webp">
        <img src="docs/images/builder-light.webp" alt="Routine Builder and Instant Scoring" width="100%">
      </picture>
      <br><br>
      <b>Build and score your routine</b><br>
      Drag products into your morning and evening routines and watch the score update as you go. Cica spreads strong actives across the week, and common conflicts can be fixed in one click.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/products-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/products-light.webp">
        <img src="docs/images/products-light.webp" alt="964-Product Catalog and Skin Quiz" width="100%">
      </picture>
      <br><br>
      <b>Find products that fit you</b><br>
      A short quiz records your skin type, sensitivity, concerns, budget and any ingredients you want to avoid. Every product in the catalog is then ranked by how well it fits you. Search works with or without Vietnamese accents.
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
      <b>Know what is inside</b><br>
      Open any product to see what each ingredient does, how irritating it can be, and whether it is on your avoid list. Can't find a product? Take a photo of the front and back of the label and Cica adds it for you.
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/ai-dark.webp">
        <source media="(prefers-color-scheme: light)" srcset="docs/images/ai-light.webp">
        <img src="docs/images/ai-light.webp" alt="Cited AI Assistant" width="100%">
      </picture>
      <br><br>
      <b>Ask an advisor that shows its sources</b><br>
      Ask about ingredients, skin concerns or products, in Vietnamese or English. Answers come with their sources, and follow-ups like <i>"which one is under 200k?"</i> just work.
    </td>
  </tr>
</table>

## Every Routine Gets a Score

<p align="center"><img src="docs/images/scoring.gif" alt="Adding a sunscreen and splitting irritating products across nights raises the routine score from 52 to 77" width="100%" /></p>

The score is not an AI guess. It comes from a set of fixed rules, so the same skin profile and routine always get the same score, and you can see exactly where each point went. Seven criteria make up the total:

| Criterion | Weight | What it checks |
|---|---|---|
| Skin Fit | 25% | Textures that suit your skin type; fragrance and drying alcohol for sensitive skin; pore-clogging ingredients for oily or acne-prone skin |
| Irritation Load | 20% | How much irritation each session adds up to, against what your skin can tolerate |
| Active Conflicts | 20% | Pairs that clash, such as a retinoid with AHA, BHA or benzoyl peroxide, or vitamin C with acids, and strong actives used twice |
| Completeness | 15% | Sunscreen in the morning, cleanser and moisturizer at night |
| Concern Coverage | 10% | Whether each of your concerns, such as acne, dark spots or aging, has an ingredient that targets it |
| Order & Structure | 5% | Layering order, retinoids in the morning, two products doing the same job |
| Budget | 5% | What the routine costs compared with your budget |

Some problems matter more than any total, so warnings put a ceiling on the score. A routine with a **critical** issue, such as an ingredient on your avoid list, can score no more than 69. A routine with a **caution** can score no more than 84. Only a routine with no warnings can reach *Great fit* (85 and up). Going a little over budget only costs points under Budget, but a routine more than 25% over your budget is also held to 84.

## Ask Cica Anything

Cica's AI advisor answers skincare questions in Vietnamese or English. Before it answers, it checks the message for medical risk. Then it either looks up the answer in its knowledge base or searches the product catalog for you.

<p align="center"><img src="docs/images/ai-assistant.gif" alt="Cica answering a skincare question with citations, recommending cleansers from the catalog, and stopping a pregnancy question with a medical referral" width="100%" /></p>

- **It shows its sources.** Answers are written from a knowledge base of 20 documents built on PubMed research, with the sources cited in the answer. A citation that doesn't match a source Cica actually found is removed before you see it. If a question isn't covered, Cica still gives a short answer, clearly marked as unsourced.
- **It recommends real products.** Ask for *"a fragrance-free cleanser for oily skin under 300k"* and Cica searches the catalog with your skin profile in mind. Prices and brands always come from the catalog. If the AI mentions one that isn't there, Cica throws that reply away and answers from the catalog data instead.
- **It knows its limits.** Questions about pregnancy, breastfeeding, severe cystic acne or skin diseases end with advice to see a dermatologist. A message like *"I'm not pregnant"* does not trigger this.
- **It understands how people actually type.** Vietnamese without accents, teencode, English, long rambling questions and quick follow-ups all work.
- **It is quick, and works offline too.** Simple questions are handled by rules and a small classifier without calling an LLM at all. Only unclear or follow-up questions go to the LLM router. With no internet or API key, Cica falls back to an offline search index.
- **It learns from feedback.** You can rate any reply with 👍 or 👎. Downvoted replies go to an admin for review, and a retrained model only replaces the current one if it does better on test data it has never seen.

<details>
<summary><b>See how a question flows through Cica</b></summary>

<p align="center"><img src="docs/images/ai-pipeline.png" alt="Cica AI pipeline: medical safety check, intent routing, then hybrid retrieval or the product catalog, then grounded generation with citations" width="100%" /></p>

To find the right passages, Cica runs keyword search (BM25), character n-gram matching and embedding search side by side, merges the results with Reciprocal Rank Fusion, and reranks them with a cross-encoder.

</details>

### How Well It Works

We tested the advisor online, using the same models as the live site, on **165 conversations** it had never seen. None of them overlap with the data used to build its search index. The set covers Vietnamese without accents, teencode, long questions, English, dermatology questions, medical safety (including negations like *"not pregnant"*), off-topic questions, product searches with constraints, and multi-turn conversations.

| Metric | Result | What it means |
|---|---|---|
| **Overall pass rate** | **89.1%** (147/165) | Test conversations Cica handled correctly |
| Right source ranked 1st / in top 3 | 78.0% / 87.9% | How often search puts the right document first, or near the top |
| Citation MRR | 0.828 | 1.0 would mean the right source is always cited first |
| Off-topic refusal / false refusal | 100% / 0.7% | Off-topic questions declined / skincare questions wrongly declined |
| Medical stop / false stop | 92.9% / 2.0% | Risky cases sent to a dermatologist / safe cases stopped by mistake |
| Product constraint accuracy | 87.5% | Recommendations that respect your budget, skin type and ingredient limits |
| Multi-turn pass rate | 95.0% (19/20) | Conversations with follow-up questions handled correctly |
| Response time (median / 95th percentile) | 6.01 s / 9.96 s | A typical reply / the slowest 5% of replies |

On top of that:

- **A second AI checked the answers.** A different model (`google/gemini-4-hydrogen`) graded 25 answers, picked across all question types, on faithfulness, relevance and safety. Average: **4.71 / 5**.
- **A regression suite guards against slipping back.** `eval_chat.py` runs 171 cases and **98.8%** pass (169/171). The right document is in the top 3 for 98.9% of them, and every refusal and medical stop is correct.
- **507+ backend tests** run on every push.

## Under the Hood

```

| Part | Built with |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, dnd-kit, three.js |
| Backend | FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Scoring | Plain Python functions, with no database or LLM calls |
| AI (one `OPENROUTER_API_KEY`) | Chat `deepseek/deepseek-v4.1-flash-1017`, router `openai/gpt-6-luna`, embeddings `cohere/embed-5-fast`, rerank `cohere/rerank-5-fast`, label scan `google/gemini-4-hydrogen`. Offline fallback: BM25, n-grams and a NumPy classifier |
| Data | 964 products sold in Vietnam, 20 knowledge base documents, 55 active ingredient profiles |
| Hosting | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Your account is protected.** Passwords are hashed with scrypt, and new email addresses are confirmed with a 6-digit code. Sessions are kept in httpOnly cookies, and the database only ever stores a hash of each session token. You can see every device you are signed in on, sign any of them out, or delete all your data.

## Run It Yourself

<details>
<summary><b>Show setup steps</b> (Python 3.11+, Node.js 20+)</summary>

You don't need Docker: the sample config uses SQLite.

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

Open http://localhost:3000 and create an account. If email isn't set up, the verification code is printed in the backend terminal.

Setting up on Windows or Codespaces, or adding PostgreSQL, Google Sign-In or rate limits? The [**Developer Docs**](docs/development.md) cover these, plus the full API reference. To deploy to Vercel, Render and Supabase, follow the [Deployment Guide](docs/deploy.md).

</details>

## Good to Know

Cica is for everyday skincare. It **does not replace a dermatologist**. Pregnancy, breastfeeding, prescription skin medication and skin diseases are outside what it covers, and in those cases it will tell you to see a doctor.

The scoring weights and thresholds were set by our team from dermatology literature. They are a guide, not medical advice. The avoid list matches ingredient names only, so it is not a substitute for an allergy test. Products without a complete ingredient (INCI) list are marked as unverified.

## Team

<table>
  <tr>
    <td align="center"><a href="https://github.com/TienNg-CS"><img src="https://github.com/TienNg-CS.png?size=120" width="80" alt="TienNg-CS"><br><b>Tien Nguyen</b></a><br><sub>@TienNg-CS</sub></td>
    <td align="center"><a href="https://github.com/aburner23"><img src="https://github.com/aburner23.png?size=120" width="80" alt="aburner23"><br><b>Dinh Quang Phuc An</b></a><br><sub>@aburner23</sub></td>
  </tr>
</table>

## Acknowledgements

- [PubMed](https://pubmed.ncbi.nlm.nih.gov/), from the U.S. National Library of Medicine, for the research behind the knowledge base.
- [OpenRouter](https://openrouter.ai/) for access to the chat, routing, embedding, rerank and vision models.
- [Next.js](https://nextjs.org/), [FastAPI](https://fastapi.tiangolo.com/), [Tailwind CSS](https://tailwindcss.com/), [shadcn/ui](https://ui.shadcn.com/), [dnd-kit](https://dndkit.com/) and [three.js](https://threejs.org/).
- The [Be Vietnam Pro](https://fonts.google.com/specimen/Be+Vietnam+Pro) and [Fraunces](https://fonts.google.com/specimen/Fraunces) fonts (SIL Open Font License).
- Banner background: [Monstera leaf photo](https://commons.wikimedia.org/wiki/File:Fruit_Salad_Plant_(Monstera_deliciosa)_2.jpg) by Mokkie, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), via Wikimedia Commons, recoloured. The banner image is shared under the same license.

## License

- **Source code:** [MIT License](LICENSE).
- **PubMed data:** covered by its own license, in [.licenses/pubmed_database_LICENSE.txt](.licenses/pubmed_database_LICENSE.txt).
- **Brand names, product details and product images** belong to their owners and are used only for education, not for profit.
