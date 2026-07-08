# MSME Financial Health Card

Prototype for IDBI Innovate 2026, Track 03 — an AI/ML-driven Financial Health
Card for New-to-Credit (NTC) / New-to-Bank (NTB) MSMEs. It aggregates
alternate data (GST, UPI, EPFO, Account Aggregator-style signals), computes a
transparent multidimensional health score, and produces a plain-language
explanation via the Groq API.

**Live demo:** [idbi-innovate-2026.vercel.app](https://idbi-innovate-2026.vercel.app/)
(backend API: [idbi-innovate-2026.onrender.com](https://idbi-innovate-2026.onrender.com))

> The backend is hosted on Render's free tier, which spins down after 15
> minutes of inactivity — the first request after idle can take ~30-50s to
> wake up. A keep-alive workflow (`.github/workflows/keep-alive.yml`) pings
> it every 10 minutes to keep the demo responsive for judges.

See [`docs/architecture.md`](docs/architecture.md) for the full architecture
diagram and how this prototype maps to a production ULI/OCEN/AA integration.

## Repository layout

```
data_generator/   Synthetic MSME data generator
scoring_engine/    Weighted rule-based scoring engine
api/               FastAPI service (list, detail, LLM explanation) - deployed on Render
frontend/          React (Vite) dashboard - deployed on Vercel
data/              Generated data + scored output (created by running the scripts)
docs/              Architecture diagram
```

## Setup (backend)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Set your Groq API key (required only for the LLM explanation endpoint)
and, optionally, the origins allowed to call the API — copy `api/.env.example`
to `api/.env` and fill in real values, or export them directly:

```bash
export GROQ_API_KEY=gsk_...     # Windows PowerShell: $env:GROQ_API_KEY="gsk_..."
export ALLOWED_ORIGINS=http://localhost:5173
```

## Running it end-to-end

Run these in order — each step writes files the next step reads.

**1. Generate synthetic data**

```bash
python data_generator/generate_synthetic_data.py
```

Writes `data/msme_synthetic_data.json` (200 MSME profiles).

**2. Run the scoring engine**

```bash
python scoring_engine/health_card_scorer.py
```

Writes `data/msme_scored.json` and `data/msme_scored_summary.csv`. The
scoring rationale (weights, formulas, why each one was chosen) is documented
in the module docstring and inline comments in
[`scoring_engine/health_card_scorer.py`](scoring_engine/health_card_scorer.py).

**3. Start the API**

```bash
uvicorn api.main:app --reload --port 8000
```

Endpoints:
- `GET /msmes` — list all scored MSMEs (summary fields)
- `GET /msmes/{msme_id}` — full sub-score breakdown for one MSME
- `GET /msmes/{msme_id}/explanation` — LLM-generated plain-language explanation

**4. Start the frontend**

```bash
cd frontend
npm install
npm run dev
```

Copy `frontend/.env.example` to `frontend/.env.local` first if you need to
point at a non-default API URL. Opens at `http://localhost:5173`. Requires
the API (step 3) to be running.

## Deployment

- **Backend** deploys to [Render](https://render.com) via the root
  `Dockerfile` (Docker runtime). See the Dockerfile comments and
  `api/.env.example` for required environment variables (`GROQ_API_KEY`,
  `ALLOWED_ORIGINS`). Live at `https://idbi-innovate-2026.onrender.com`.
- **Frontend** deploys to [Vercel](https://vercel.com) from the `frontend/`
  directory. `VITE_API_BASE_URL` is set in the Vercel project settings to
  the Render URL above. Live at `https://idbi-innovate-2026.vercel.app`.
- A scheduled GitHub Actions workflow
  (`.github/workflows/keep-alive.yml`) pings the Render backend every 10
  minutes so it doesn't spin down between demos.

## Scoring methodology (summary)

Five sub-scores (0-100), combined into an overall score with documented
weights:

| Sub-score | Weight | Derived from |
|---|---|---|
| Cash Flow Stability | 25% | UPI daily inflow/outflow variance, positive-cash-flow-day ratio, trend |
| Revenue Consistency | 25% | GST monthly turnover variance, trend, filing regularity |
| Liquidity Behavior | 20% | Overdraft usage, bounced payments, balance-to-turnover coverage |
| Formalization / Compliance | 15% | EPFO registration, employee count, PF compliance ratio |
| Digital Footprint Depth | 15% | How much alternate data actually exists (the "credit visibility" signal itself) |

Risk bands: **Strong** (≥70), **Developing** (45-69), **Fragile** (<45), with
a separate **thin-file** flag for MSMEs with low digital footprint — so a
genuinely fragile business is distinguished from one that's simply
data-sparse. Full rationale for every weight and formula is in
[`scoring_engine/health_card_scorer.py`](scoring_engine/health_card_scorer.py).
