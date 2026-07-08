# Architecture

```mermaid
flowchart LR
    subgraph Sources["Alternate Data Sources"]
        GST["GST Filings"]
        UPI["UPI / Bank Transactions"]
        EPFO["EPFO Records"]
        AA["Account Aggregator Signals"]
    end

    subgraph Prototype["This Prototype"]
        Gen["Synthetic Data Generator\n(data_generator/)"]
        RawStore[("data/msme_synthetic_data.json")]
        Scoring["Scoring Engine\n5 weighted sub-scores\n(scoring_engine/)"]
        ScoredStore[("data/msme_scored.json")]
        API["FastAPI Layer\n(api/)"]
        LLM["Groq API (Llama 3.3 70B)\nplain-language explanation"]
        Dashboard["React Dashboard (Vite)\n(frontend/) - deployed on Vercel"]
    end

    subgraph Future["Future State (not built here)"]
        ULI["ULI / OCEN Integration"]
        RealAA["Real Account Aggregator\n(consent-based data pull)"]
        RealGST["GSTN API"]
        RealEPFO["EPFO API"]
    end

    GST -.->|"replaces synthetic GST"| RealGST
    UPI -.->|"replaces synthetic UPI"| RealAA
    EPFO -.->|"replaces synthetic EPFO"| RealEPFO
    RealGST -.-> Gen
    RealAA -.-> Gen
    RealEPFO -.-> Gen
    ULI -.->|"score/consent exchange"| API

    Sources --> Gen
    Gen --> RawStore
    RawStore --> Scoring
    Scoring --> ScoredStore
    ScoredStore --> API
    API --> LLM
    API --> Dashboard
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| **Synthetic Data Generator** (`data_generator/`) | Produces 200 realistic MSME profiles spanning strong / developing / fragile / credit-invisible archetypes, standing in for real GST/UPI/EPFO/AA feeds. |
| **Scoring Engine** (`scoring_engine/`) | Transparent, weighted rule-based model. Computes 5 sub-scores from raw data, combines them into an overall Health Card score and risk band. No black-box ML — every number traces to a documented formula. |
| **API Layer** (`api/`) | FastAPI service exposing the scored portfolio, per-MSME breakdowns, and an LLM-generated plain-language explanation (Groq API, Llama 3.3 70B). Deployed on Render (Docker runtime). |
| **Dashboard** (`frontend/`) | React (Vite) app for lenders/relationship managers: portfolio list/search, per-MSME radar chart, explanation, and raw data drill-down. Deployed on Vercel, calls the API over HTTP via `VITE_API_BASE_URL`. |

## Future state: real data integration

In production, the boxes on the left (GST, UPI, EPFO, AA) would be replaced by:

- **ULI (Unified Lending Interface) / OCEN** — standardized loan origination and data-sharing rails connecting lenders to data providers.
- **Real Account Aggregator (AA) framework** — consent-based pull of bank statements and transaction history, replacing the synthetic UPI/AA signals.
- **GSTN API** — live GST filing and turnover data.
- **EPFO API** — live employee/PF compliance data.

The **scoring engine, API, and dashboard would not need to change** — they already treat the raw data as a set of fields (turnover history, filing delays, daily inflow/outflow, employee count, PF compliance, overdraft/bounce counts) rather than depending on the synthetic generator specifically. Swapping the ingestion layer is the only change required.
