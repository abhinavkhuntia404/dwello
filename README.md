# DWELLO — Adaptive Urban Energy Intelligence

> **Cities that understand their energy.**

**Live Application:** [https://dwello-iad7.vercel.app/](https://dwello-iad7.vercel.app/)  
**API Health & Docs:** [https://dwello-backend-231c.onrender.com/api/v1/docs](https://dwello-backend-231c.onrender.com/api/v1/docs)

DWELLO is a city-scale electricity simulation, adaptive digital-twin, and autonomous grid research platform. It separates physical grid simulation, digital twin state estimation, multi-agent forecasting/coordination, mathematical optimization with deterministic AC power-flow validation, and a control-room interface—starting from an interactive public landing experience that transforms via an energy nucleus into the live simulation dashboard.

---

## Core Engineering Principles

1. **Backend as Source of Truth:** All simulation, AC power-flow, digital twin calibration, and optimization validation run in Python (`FastAPI`). The frontend never fabricates or computes grid state.
2. **Strict Separation of Concerns:**
   - **Simulation:** What the physical and behavioural models say is happening.
   - **Digital Twin:** The evolving graph + behavioural representation of observations, residuals, and calibrated model versions.
   - **Intelligence & Automation:** What specialized agents forecast and what the optimizer proposes—never executed until validated against electrical constraints.
3. **Deterministic & Reproducible:** Fixed-step simulation clock (`1 simulated second` per tick by default) with independent SHA-256 subsystem RNGs (`demand`, `events`, `weather`, `ev`, `assets`) and checkpoint snapshot/restore.
4. **Simulation-Only Safety:** Zero live SCADA integration, switching, or hardware actuation. Failed or infeasible schedules are rejected with explicit reasons and routed to a validated fallback policy.
5. **Transparent Provenance:** External weather (`Open-Meteo`) and benchmark feeder parameters (`IEEE 33-bus`) are strictly separated from synthetic events and model estimates.

---

## System Architecture

```mermaid
flowchart LR
  EXT["External Data<br/>Open-Meteo / Fallback"] --> SIM["Simulation Core<br/>Clock · Demand AR(1) · Solar · BESS · EV"]
  SIM --> GRID["Electrical Network<br/>IEEE 33-Bus AC Power Flow"]
  SIM --> TWIN["Digital Twin<br/>NetworkX Physical Graph + Behavioural Drift"]
  TWIN --> AGENTS["Intelligence Layer<br/>9 Typed Agents + Calibrated Forecasts"]
  AGENTS --> OPT["Optimization & Safety<br/>Pyomo/HiGHS + AC Validation + Fallback"]
  OPT --> UI["Next.js Control Room<br/>WebSocket Deltas + Landing Nucleus"]
```

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | Next.js 15, React 19, TypeScript, Tailwind CSS v4, Zustand, Framer Motion, Lucide |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), Hypercorn / Uvicorn |
| **Power System** | `pandapower` (IEEE 33-bus `case33bw`) with Backward/Forward Sweep AC fallback |
| **Optimization** | `Pyomo` + `HiGHS` (`appsi_highs`) with analytical LP dispatch fallback |
| **Graph & Data** | `NetworkX`, `NumPy`, `Pandas`, PostgreSQL / TimescaleDB (SQLite dev fallback) |
| **Testing** | `pytest` + `pytest-asyncio` + `httpx`, `Vitest` + Testing Library |
| **Deployment** | Docker Compose, Render (`render.yaml`), Vercel |

---

## Implemented Modules & Pages

### Public Landing & Signature Transition (`/`)
- Continuous scroll-driven scientific energy network background (`ScrollEnergyBackground`) with 8 progression stages (`NUCLEUS` → `FOUNDER`).
- Interactive Digital Twin preview (`City View` / `Engineering View`) and miniature scenario demo (`Heatwave`, `Solar Generation Drop`, `EV Charging Surge`).
- **Energy Nucleus Transition:** Clicking **Enter DWELLO** collapses the landing page into a continuously orbiting energy nucleus and expands into the live `/overview` dashboard behind an opaque transition overlay.

### Control Room & Research Workspace
| Route | Capability |
| :--- | :--- |
| `/overview` | Live total demand, solar generation, net grid import, BESS SOC, AR(1) demand decomposition, and read-only Time-Travel Tick Inspector |
| `/city-twin` | Isometric 3-zone spatial Digital Twin (`Residential`, `Commercial`, `Industrial`) with weather overlay, asset inspector, and **Trace in Grid** cross-linking |
| `/grid` | Interactive IEEE 33-bus (12.66 kV) engineering schematic with `Voltage`, `Loading`, and `Violations` overlays and bus/line inspector |
| `/scenarios` | **Scenario Studio** for injecting, scheduling, and cancelling disturbances (`demand_spike`, `ev_surge`, `temperature_increase`, `cloud_cover`, `solar_drop`, `occupancy_change`) |
| `/automation` | 4 operating modes (`AUTONOMOUS`, `MANUAL`, `OBSERVE_ONLY`, `EMERGENCY_SIMULATION`), controller switcher, manual proposal approval, and full Decision Explainability records |
| `/agents` | 9-agent roster (`weather`, `demand`, `solar`, `behaviour`, `ev`, `storage`, `grid_health`, `optimization`, `supervisor`), calibrated confidence, +300s forecasts, and structured message bus |
| `/weather` | Cached Open-Meteo / deterministic fallback meteorological series for Bengaluru reference coordinates (`12.9716° N, 77.5946° E`) |
| `/behaviour` | Observed vs Twin-Predicted demand, residual MAE/RMSE/95% CI, persistent drift detection, 70/30 chronological holdout calibration, and version rollback |
| `/research` | **Research Lab & Grid Stress Test** comparing `Baseline`, `Centralized`, and `Multi-Agent` controllers under identical seeds, with CSV & JSON exports |
| `/asset-health` | Simulated asset loading, thermal stress, degradation estimates, and maintenance priority (`model_estimate`) |
| `/settings` | Simulation parameters, data provenance, and benchmark attributions |

---

## Repository Structure

```text
dwello/
├── apps/
│   ├── backend/
│   │   ├── app/
│   │   │   ├── api/v1/          # REST & WebSocket endpoints (/api/v1)
│   │   │   ├── agents/          # Typed message schemas & 9-agent orchestrator
│   │   │   ├── automation/      # 4-mode controller & decision explainability
│   │   │   ├── city/            # 3-zone city & DER asset builder
│   │   │   ├── core/            # Settings & asyncpg URL normalization
│   │   │   ├── database/        # Async SQLAlchemy models & session
│   │   │   ├── demand/          # Diurnal + weather-sensitive + AR(1) demand
│   │   │   ├── digital_twin/    # NetworkX physical graph + behavioural drift
│   │   │   ├── ev/              # EV fleet arrival/departure & flexibility
│   │   │   ├── grid/            # IEEE 33-bus AC power flow & validator
│   │   │   ├── maintenance/     # Simulated asset health indicators
│   │   │   ├── optimization/    # Pyomo/HiGHS + LP fallback + emergency policy
│   │   │   ├── renewable/       # Capacity-bounded rooftop solar PV
│   │   │   ├── research/        # Multi-controller benchmark & CSV/JSON export
│   │   │   ├── scenarios/       # Disturbance scheduling & modifiers
│   │   │   ├── simulation/      # Fixed-step clock, RNGs, manager, checkpoints
│   │   │   ├── storage/         # Energy-conserving BESS engine
│   │   │   └── weather/         # Open-Meteo provider, cache & fallback
│   │   └── tests/               # 21 pytest unit, integration & system tests
│   └── frontend/
│       ├── app/                 # Next.js App Router pages
│       ├── components/          # Landing, Transition Overlay, AppShell
│       ├── hooks/               # WebSocket delta hook
│       ├── services/            # Typed REST API client
│       ├── stores/              # Zustand simulation & transition stores
│       └── __tests__/           # Vitest component & transition tests
├── docs/                        # Architecture, API, assumptions, methodology
├── infrastructure/
│   ├── database/init.sql        # PostgreSQL + TimescaleDB schema
│   └── docker/                  # Production Dockerfiles
├── .github/workflows/ci.yml     # GitHub Actions CI
├── docker-compose.yml
├── render.yaml                  # Render Blueprint (Backend + PostgreSQL)
├── run.bat                      # Windows local dev launcher
└── run-prod.bat                 # Windows local production launcher
```

---

## Quick Start

### Option 1: Windows One-Click Launcher
```powershell
cd d:\dwello
.\run.bat        # Development mode (hot reload)
# or
.\run-prod.bat   # Production Next.js build + Hypercorn backend
```
Opens `http://localhost:3000` (Landing Page) and `http://127.0.0.1:8000/api/v1/docs` (OpenAPI).

### Option 2: Manual Local Setup

**Backend:**
```bash
cd apps/backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd apps/frontend
npm install
npm run dev
```

### Option 3: Docker Compose
```bash
cp .env.example .env
docker compose up --build
```

---

## Cloud Deployment

- **Backend (Render Blueprint):** Connect this repository in Render (`render.yaml` provisions `dwello-db` PostgreSQL and `dwello-backend` Docker service with `/api/v1/health` check).
- **Frontend (Vercel):** Import this repository with **Root Directory** set to `apps/frontend`, and configure:
  - `NEXT_PUBLIC_API_URL=https://<your-backend-domain>/api/v1`
  - `NEXT_PUBLIC_WS_URL=wss://<your-backend-domain>/api/v1/ws`
- Set `CORS_ORIGINS` on the backend to your Vercel deployment URL.

---

## Running Tests

```bash
# Backend (21 tests)
cd apps/backend
pytest -v

# Frontend (3 tests + production build)
cd apps/frontend
npm test
npm run build
```

---

## Data Provenance & Safety Disclaimer

- **Meteorological Data:** Uses [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) for Bengaluru reference coordinates (`12.9716° N, 77.5946° E`) with a deterministic diurnal fallback when offline. This is **not** a claim about real utility feeder topology.
- **Electrical Network:** Based on the documented **IEEE 33-bus** radial distribution test feeder (`case33bw`, 12.66 kV).
- **Safety:** DWELLO V1 is strictly a **simulation-only** research platform. It does not connect to live SCADA systems or actuate physical electrical hardware.

---

## Author

**Abhinav Khuntia** — Founder & Builder, DWELLO  
[GitHub](https://github.com/abhinavkhuntia404) · [LinkedIn](https://www.linkedin.com/in/abhinav-khuntia-8407172a7/) · [Instagram](https://www.instagram.com/_abhinavkhuntia_/)
