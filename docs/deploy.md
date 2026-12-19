# Deploying Cica

| Part | Service | Plan |
|---|---|---|
| Frontend (Next.js, `frontend/`) | Vercel | Hobby (free) |
| Backend (FastAPI, `backend/`) | Render, preconfigured in `render.yaml` | Free |
| Database (PostgreSQL) | Supabase | Free |
| Email (verification codes, password resets) | Resend, sent over its HTTP API; needs your own domain | Free (100 emails/day, 3,000/month) |

Deploy from the `main` branch. Follow the steps in order, because each step needs the address from the one before.

The browser only talks to Vercel. Vercel forwards every `/api/*` request to the backend on Render, so there is no CORS or cross-domain cookie setup.

## 1. Supabase (database)

1. Create a new project in the **Southeast Asia (Singapore)** region. Save the database password.
2. Click **Connect** at the top of the project page, choose **Session pooler** and copy the connection string. It looks like:
   `postgresql://postgres.<project-ref>:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`
3. Replace `[YOUR-PASSWORD]` with the real password. If the password has special characters (`@ : / # ?`…), percent-encode them (for example `@` becomes `%40`), or reset it to letters and digits only.

Use the **Session pooler**, not *Direct connection*: Supabase's direct connection is IPv6-only, and Render cannot make outbound IPv6 connections.

You don't need to create tables by hand. The backend runs the migrations and loads the product catalog every time it starts.

## 2. Resend (email)

You need your own domain (for example `skinroutine.id.vn`). Without one, Resend can only send to the account owner's own address.

1. Sign up for Resend.
2. **Domains → Add Domain**: enter your domain. If asked for a region, pick one close to your users.
3. Resend shows a few DNS records (`TXT` for SPF and DKIM, `MX` for the `send` subdomain). In the DNS settings of your domain registrar, add each record with exactly the **Type, Name (Host) and Value** that Resend shows.
   - Name: if Resend says `send` or `resend._domainkey`, enter exactly that. Many DNS panels append the domain for you; don't type the full domain if the panel already adds it.
   - The `MX` record has a Priority field: enter the number Resend shows (usually 10).
4. Go back to Resend and click **Verify**. This takes a few minutes to a few hours; you're done when the status is **Verified**.
5. **API Keys → Create API Key** with **Sending access**. Copy the key (it starts with `re_`); it is shown only once.

Don't use Gmail SMTP: Render's free plan blocks the SMTP ports (25, 465, 587), so the mail never leaves. Resend sends over HTTPS, which is not blocked.

The code also supports Brevo (`BREVO_API_KEY`) and Mailjet (`MAILJET_API_KEY` + `MAILJET_SECRET_KEY`). Resend is used first when its key is set.

## 3. Render (backend)

1. **New → Blueprint**, then pick this repository. Render reads `render.yaml` and creates the `skinroutine-api` service (branch `main`, directory `backend`, region Singapore).
2. Fill in the variables Render asks for:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | The Session pooler string from step 1 |
   | `RESEND_API_KEY` | The key from step 2 |
   | `SMTP_FROM` | `Cica <no-reply@your-domain>` (must be on the domain verified in Resend) |
   | `GOOGLE_CLIENT_ID` | Google Sign-In client ID (leave empty to turn Google sign-in off) |
   | `OPENROUTER_API_KEY` | Optional. Without it the assistant still answers from the knowledge base, but no LLM rewrites the answers and label reading from photos is off |
   | `FRONTEND_URL`, `CORS_ORIGINS` | Leave empty for now; set them in step 5 |

3. When the deploy finishes, open `https://<service-name>.onrender.com/health`. You should see `{"status":"ok"}`. Copy the address `https://<service-name>.onrender.com`.

## 4. Vercel (frontend)

1. **Add New → Project**, then import this repository.
2. **Root Directory**: `frontend`. Framework: Next.js (detected automatically).
3. **Environment Variables**: `BACKEND_URL` = the Render address from step 3 (no trailing `/`).
4. Deploy. Under *Settings → Git*, the **Production Branch** is `main`.

`BACKEND_URL` is read at build time. After changing it, **Redeploy** for it to take effect.

## 5. Connect the two ends

1. Render → service → **Environment**: set `FRONTEND_URL` and `CORS_ORIGINS` to the Vercel address, for example `https://skinroutine.vercel.app`. Render redeploys on its own.
2. Google Cloud Console → **APIs & Services → Credentials** → the app's OAuth client → **Authorized JavaScript origins**: add the Vercel address. Without this, the Google sign-in button shows an error.

## 6. Check

- Open the Vercel site, sign up with a new account and get the verification code by email (check Spam too).
- Take the quiz, open the Routine Builder and try the AI page.
- Sign out and sign back in. If your routine is still there, the Supabase database is working.

If no email arrives: Render → **Logs**, look for the line `Resend refused email`. Resend states the reason; usually the domain is not verified yet, `SMTP_FROM` is on a different domain, or the key is wrong.

## Free-plan caveats

- **Render Free sleeps** after about 15 minutes without requests; the first visit afterwards waits about a minute. Open the site a few minutes before a demo.
- **Supabase Free pauses the project** after a long idle period; click *Restore* in the dashboard to bring it back.
- **Resend Free**: 100 emails a day, 3,000 a month.
- The backend runs **a single process** (see the start command in `render.yaml`): the assistant keeps its search index and its daily LLM call limit in memory. Don't add `--workers`.
