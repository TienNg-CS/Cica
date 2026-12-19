# Data schema and API contract

The source of truth is `backend/app/models.py`. This page explains the fields and how to use them.

## 1. Product (`Product`)

| Field | Type | Notes |
|---|---|---|
| `id` | string | Slug of lowercase letters, digits and hyphens, e.g. `cerave-foaming-cleanser`. Never changes after creation. |
| `name` | string | Product name as printed on the packaging. |
| `brand` | string | Brand. |
| `category` | enum | `makeup_remover`, `cleanser`, `toner`, `essence`, `serum`, `treatment`, `eye_cream`, `moisturizer`, `sunscreen` |
| `texture` | enum, optional | `liquid`, `gel`, `foam`, `lotion`, `cream`, `balm`, `oil`. Affects the skin-fit score. |
| `price_vnd` | int, optional | Reference price (VND) for the size in `size`. |
| `size` | string, optional | `"236ml"`, `"50g"`... |
| `skin_types` | list, optional | Skin types the maker recommends. Leave empty if it suits all skin types. |
| `ingredients` | list[string] | The **complete INCI list, in the order** printed on the packaging. |
| `actives` | list, optional | Actives with their concentration when the brand discloses it, e.g. `{"name": "bha", "percent": 2}`. |
| `verified` | bool | Set to `true` only after the INCI list and price were checked against an official source. |
| `source_url` | string, optional | Link to the source used for that check. |

Valid values for `actives[].name`: `retinoid`, `aha`, `bha`, `pha`, `vitamin_c` (L-ascorbic acid only), `vitamin_c_derivative`, `niacinamide`, `benzoyl_peroxide`, `azelaic_acid`, `tranexamic_acid`, `arbutin`, `hyaluronic_acid`, `ceramide`, `centella`, `panthenol`, `peptide`, `zinc`.

The system **detects** actives and flags (fragrance, drying alcohol, essential oils, comedogenic ingredients, SLS) from `ingredients` on its own, so you only need to list `actives` when you know the concentration or when the INCI list doesn't make the active clear.

### Adding products to the catalog

1. Copy the INCI list from the packaging or the brand's official page, keeping its order. Order matters: drying alcohol only counts when it is among the first 10 ingredients.
2. Record a concentration only when the brand discloses it, e.g. "Niacinamide 10%".
3. Take the price from an official distributor or an official e-commerce store, together with its `size`.
4. Once checked, set `verified: true` and fill in `source_url`.
5. You can split the data into several JSON files with the same format as `backend/app/data/products.seed.json` and load each one with `python -m scripts.seed path/to/file.json`. The script upserts by `id`, so running it again is safe.

> The catalog has 964 products. Products whose INCI list is not complete yet have `verified: false`.

## 2. Profile and routine

```json
{
  "profile": {
    "skin_type": "combination",
    "sensitivity": "medium",
    "concerns": ["acne", "dark_spots"],
    "experience": "beginner",
    "budget_vnd": 1000000,
    "avoid_fragrance": false
  },
  "routine": {
    "am": ["cerave-foaming-cleanser", "the-ordinary-niacinamide-10-zinc-1", "beauty-of-joseon-relief-sun"],
    "pm": ["bioderma-sensibio-h2o", "cerave-foaming-cleanser", "cerave-pm-facial-moisturizing-lotion"]
  }
}
```

`POST /score` takes exactly this body and returns a `ScoreResult`: the total score, a grade, the 7 criteria (with weights and reasons), a list of issues (`danger`/`warning`/`info`) and the score of each product in the routine.

## 3. Routine frames (`RoutineFrame`)

A client can send a routine outline to `POST /frames`:

```json
{
  "profile": { "skin_type": "oily", "sensitivity": "low", "concerns": ["acne"], "experience": "beginner" },
  "am": [
    { "category": "cleanser" },
    { "category": "serum", "suggested_actives": ["niacinamide"] },
    { "category": "sunscreen" }
  ],
  "pm": [
    { "category": "cleanser" },
    { "category": "treatment", "suggested_actives": ["bha"], "note": "2-3 nights/week" },
    { "category": "moisturizer" }
  ],
  "notes": "Summary of the advice",
  "source": "rag"
}
```

Response:

```json
{ "id": "3343eb0e7048448abe4e28a5e50d455e", "builder_path": "/builder?frame=3343eb0e7048448abe4e28a5e50d455e" }
```

Send the user to `<frontend address><builder_path>`. The Routine Builder fills in the profile and shows a checklist of the steps. A routine made from a frame is stored separately and does not overwrite the routine the user built themselves.

Rules:
- `category` and `suggested_actives` must use the enums above; otherwise the API returns `422`.
- Every `profile` field except `skin_type` has a default.
- Out-of-scope cases (pregnancy, breastfeeding, prescription medication, serious underlying skin conditions) should get a referral to a dermatologist, not a frame.

## 4. User products

When a product is missing from the catalog, a signed-in user can add their own. It is **visible to and usable by its owner only**: it lives in the `user_products` table and never appears in `GET /products`, `GET /products/{id}` or `GET /products/facets`.

The create/update body (`UserProductIn`) has the `Product` fields except `id`, `verified` and `source_url`:

| Field | Constraints |
|---|---|
| `name`, `brand` | Required, 1–120 characters (leading and trailing spaces are trimmed). |
| `category` | Required, one of the 9 categories. |
| `texture`, `price_vnd` (0–100,000,000), `size` (≤ 40 characters), `skin_types` | Optional. |
| `ingredients` | Required, 1–150 ingredients, each ≤ 200 characters. Empty entries are dropped. |
| `actives` | Optional, ≤ 20. On save, the server **drops every active it cannot detect from `ingredients`**, so a misread photo cannot add actives by itself. |

The server creates the `id` as `u-` + 32 hex characters (catalog seeds may not use the `u-` prefix). The response is a `ProductOut` like the catalog's, with `custom: true`, `verified: false` and `source_url: null`. Each account can have at most 100 products.

| Method | Path | Does | Errors |
|---|---|---|---|
| `GET` | `/me/products` | Your products, newest first | 401 |
| `POST` | `/me/products` | Add (201) | 400 limit of 100 reached, 401, 422 |
| `PUT` | `/me/products/{id}` | Update | 401, 404 not yours, 422 |
| `DELETE` | `/me/products/{id}` | Delete (204) and remove the id from the saved routine | 401, 404 |
| `POST` | `/me/products/preview` | Body `{ingredients, actives}`; returns `{active_classes, flags}` as a preview, saves nothing | 401, 422 |
| `POST` | `/me/products/read-label` | Body `{front, back}`, each image `{media_type, data}` (`data` is base64 of a JPEG/PNG/WebP ≤ 4MB). Returns `{draft, active_classes, flags}`; saves nothing | 400 broken image, 401, 413 image too large, 415 wrong type, 429 out of reads, 502 AI error, 503 feature off |

`draft` holds `is_skincare_product`, `english_label` (false when the label has no English ingredient list; `ingredients` is then empty), `name`, `brand`, `category`, `texture`, `size`, `skin_types`, `ingredients`, `actives` and `warnings` (written in the request's language).

`POST /score` and `GET /products/{id}/ingredients` take an **optional** token: a `u-…` id is found only with its owner's token. Without a token, or with someone else's, `/score` returns `422` (`unknown_ids`) and the ingredients page returns `404`. `GET /meta` also includes `label_reader_enabled`.
