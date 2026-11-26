# ResearchMate AI — Production Deployment Guide
**Vercel (React/Vite Frontend) + Render (FastAPI Backend & PostgreSQL)**

This guide provides step-by-step instructions for deploying ResearchMate AI for live demonstrations, faculty presentations, and production usage.

---

## Architecture Overview

```
                      ┌──────────────────────────────────────┐
                      │          Client Web Browser          │
                      └──────────────────┬───────────────────┘
                                         │
                                         ▼
                 ┌─────────────────────────────────────────────────┐
                 │          Vercel Edge Network (Frontend)         │
                 │  - React 18 + Vite SPA                          │
                 │  - Catch-all client-side rewrites (vercel.json) │
                 └───────────────────────┬─────────────────────────┘
                                         │ HTTPS (/api/v1)
                                         ▼
                 ┌─────────────────────────────────────────────────┐
                 │             Render Web Service (Backend)        │
                 │  - FastAPI + Uvicorn/Gunicorn Workers           │
                 │  - Startup schema auto-migration (start.sh)     │
                 │  - In-memory & DB persistent synthesis cache   │
                 └──────────────┬───────────────────┬──────────────┘
                                │                   │
             pgvector / asyncpg │                   │ Google Gemini / OpenAI
                                ▼                   ▼
┌─────────────────────────────────────────┐  ┌──────────────────────────────┐
│        Render Managed PostgreSQL        │  │     Upstream Generative AI   │
│  - pgvector (vector extension)          │  │  - gemini-3.5-flash          │
│  - HNSW Index on paper chunks           │  │  - gemini-embedding-001      │
│  - synthesis_caches table               │  │  - OpenAlex Academic API     │
└─────────────────────────────────────────┘  └──────────────────────────────┘
```

---

## 1. Push Repository to GitHub

Ensure all files are committed and pushed to your GitHub repository:

```bash
git status
git add .
git commit -m "chore: prepare repository for Vercel and Render deployment"
git branch -M main
git remote add origin https://github.com/<your-username>/researchmate-ai.git
git push -u origin main
```

*(Note: Secrets in `.env`, build artifacts in `dist/`, `node_modules/`, and `.venv/` are automatically ignored by `.gitignore` while `.env.example` templates remain tracked).*

---

## 2. Deploy Backend on Render

You can deploy on Render using either the **Automated Blueprint** or **Manual Configuration**.

### Option A: Automated Blueprint (Recommended)
1. Log in to [Render Dashboard](https://dashboard.render.com/).
2. Click **New +** $\rightarrow$ **Blueprint**.
3. Connect your GitHub repository (`researchmate-ai`).
4. Render will detect [`render.yaml`](file:///n:/researchmate-ai/render.yaml) at the repository root and provision:
   - A managed PostgreSQL 16 database (`researchmate-db`).
   - A FastAPI Python web service (`researchmate-backend`).
5. In the prompt for secret variables, provide your `OPENAI_API_KEY` (Gemini API key).
6. Click **Apply**.

---

### Option B: Manual Configuration

#### Step 2.1: Create Render PostgreSQL Database
1. Go to **New +** $\rightarrow$ **PostgreSQL**.
2. Set:
   - **Name**: `researchmate-db`
   - **Database**: `researchmate`
   - **User**: `postgres`
   - **Region**: Select region closest to your audience (e.g., *Oregon (US West)* or *Frankfurt*).
   - **PostgreSQL Version**: `16`
   - **Plan**: `Free` or `Starter`
3. Click **Create Database**.
4. Once provisioned, copy the **Internal Database URL** (if deploying backend on Render in the same region) or **External Database URL**.
5. Connect to the database via Render Web Shell or local `psql` to verify the `vector` extension:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   *(Note: `backend/start.sh` automatically runs `CREATE EXTENSION IF NOT EXISTS vector` on boot via `init_db.py`).*

#### Step 2.2: Create Render Web Service (FastAPI)
1. Go to **New +** $\rightarrow$ **Web Service**.
2. Connect your GitHub repository.
3. Configure the service settings:
   - **Name**: `researchmate-backend`
   - **Region**: Same region as your database.
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**:
     ```bash
     pip install --upgrade pip && pip install -r requirements.txt
     ```
   - **Start Command**:
     ```bash
     bash start.sh
     ```
   - **Health Check Path**: `/health`

4. Add the following **Environment Variables** in the Render settings:

| Variable Name | Recommended Value / Description |
|---|---|
| `PYTHON_VERSION` | `3.12.9` |
| `APP_ENV` | `production` |
| `DATABASE_URL` | Paste your Render PostgreSQL connection string *(e.g. `postgres://...` or `postgresql://...` — the backend automatically normalizes this to `postgresql+asyncpg://`)* |
| `JWT_SECRET_KEY` | Generate a 32+ character random secret *(e.g. via `openssl rand -hex 32`)* |
| `CORS_ORIGINS` | `https://*.vercel.app,http://localhost:5173` *(plus your production Vercel domain once deployed)* |
| `PRESENTATION_MODE` | `true` *(disables per-IP throttling during live audience demos)* |
| `DB_POOL_SIZE` | `10` |
| `DB_MAX_OVERFLOW` | `20` |
| `OPENAI_API_KEY` | Your Google Gemini API Key *(or OpenAI API key)* |
| `OPENAI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `OPENAI_CHAT_MODEL` | `gemini-3.5-flash` |
| `OPENAI_EMBEDDING_MODEL` | `gemini-embedding-001` |
| `OPENAI_EMBEDDING_DIMENSIONS` | `1536` |

5. Click **Create Web Service**.
6. When deployment completes, note your backend URL (e.g., `https://researchmate-backend.onrender.com`).
7. Verify health: visit `https://researchmate-backend.onrender.com/health` in your browser. It should return:
   ```json
   {"status":"ok","app":"ResearchMate AI","environment":"production","database":"connected"}
   ```

---

## 3. Deploy Frontend on Vercel

1. Log in to [Vercel](https://vercel.com/) and click **Add New...** $\rightarrow$ **Project**.
2. Select your `researchmate-ai` GitHub repository.
3. In the configuration screen:
   - **Framework Preset**: `Vite`
   - **Root Directory**: Click `Edit` and select `frontend`.
   - **Build Command**: `npm run build` (Default)
   - **Output Directory**: `dist` (Default)
4. Under **Environment Variables**, add:

| Name | Value | Note |
|---|---|---|
| `VITE_API_BASE_URL` | `https://researchmate-backend.onrender.com/api/v1` | Your live Render backend URL |

5. Click **Deploy**.
6. Vercel will build and deploy the React application.
7. Note your Vercel deployment URL (e.g., `https://researchmate-ai.vercel.app`).
8. The included [`frontend/vercel.json`](file:///n:/researchmate-ai/frontend/vercel.json) ensures that client-side routes (e.g. `/workspaces/:workspaceId`, `/login`, `/dashboard`) reload smoothly without 404s.

---

## 4. Live Presentation & Faculty Demo Pre-Warming

To ensure zero latency, zero cold starts, and seamless responses during your live defense:

### 15 Minutes Before the Presentation:
1. **Wake up the Render Free Instance**:
   - Free Render Web Services spin down after 15 minutes of inactivity.
   - Send an initial request to `https://researchmate-backend.onrender.com/health` to spin up the container and establish the database connection pool.
2. **Log In and Pre-load Golden Workspaces**:
   - Open your deployed Vercel frontend.
   - Log in with your demo account.
   - Open your target workspace (e.g., *16-Bit Low-Power Restoring Divider VLSI Architecture*).
3. **Pre-warm Synthesis Caches**:
   - Click into the 3 imported papers to verify their structured summaries are loaded.
   - Run **Research Gap & Scope Analysis** once: results are saved in PostgreSQL `synthesis_caches`, ensuring that re-running during the presentation is instantaneous ($<100\text{ ms}$).
4. **Presentation Mode Verification**:
   - Verify `PRESENTATION_MODE=true` is set on Render: this ensures all 50–60 attendees sharing the university/auditorium Wi-Fi IP will not trigger rate limits.

---

## 5. Troubleshooting & Maintenance

* **CORS Block (`No 'Access-Control-Allow-Origin' header`)**:
  - Ensure your Vercel URL is included in `CORS_ORIGINS` on Render (or that `https://*.vercel.app` regex matching is enabled).
* **Database Connection Errors**:
  - If using Render External URL, ensure SSL is active. The backend automatically translates `postgres://` $\rightarrow$ `postgresql+asyncpg://` and `sslmode=require` $\rightarrow$ `ssl=require`.
* **PDF Upload Failures**:
  - The backend automatically initializes `uploads/` on boot via `lifespan` in `app/main.py`.
* **LLM Quota Fallback**:
  - If external model rate limits (HTTP 429) occur, the backend's local synthesis fallback deterministically synthesizes structured insights and research gaps from indexed paper chunks.
