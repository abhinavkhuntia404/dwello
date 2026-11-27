# DWELLO — Adaptive Urban Energy Intelligence

> **Cities that understand their energy.**

DWELLO is a city-scale electricity simulation, digital-twin, and adaptive grid intelligence research platform. It separates physical grid simulation, digital twin state estimation, multi-agent forecasting/coordination, mathematical optimization with deterministic constraint validation, and an engineering control-room interface.

## Core Principles

- **Backend as source of truth:** All simulation, power-flow, and validation logic runs in Python (`FastAPI` + `pandapower` + `Pyomo`/`HiGHS`). The frontend never fabricates or computes grid state.
- **Deterministic & reproducible:** Fixed-step simulation clock (`1 simulated second` per tick by default) with explicit seeds, configuration snapshots, and versioned models.
- **Simulation-only safety:** No live SCADA integration, switching, or hardware actuation. Every proposed schedule is validated against electrical constraints before execution in simulation, with explicit fallback policies on failure.
- **Transparent data provenance:** External weather (Open-Meteo / NASA POWER) and public datasets are cached, timestamped, and strictly separated from synthetic events and modelled assumptions.

## Project Structure

```
dwello/
├── apps/
│   ├── frontend/        # Next.js + TypeScript + Tailwind CSS control room
│   └── backend/         # FastAPI + pandapower + Pyomo + SQLAlchemy modular monolith
├── data/                # Raw, processed, weather, public_datasets, synthetic
├── infrastructure/      # Dockerfiles and PostgreSQL/TimescaleDB init SQL
├── experiments/         # Baseline, centralized, and multi_agent benchmarks
├── docs/                # Architecture, API, model assumptions, research methodology
├── docker-compose.yml
├── .env.example
└── Makefile
```

## Quick Start (Local Development)

### Backend
```powershell
cd apps/backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd apps/frontend
npm install
npm run dev
```

### Docker Compose
```powershell
cp .env.example .env
docker compose up --build
```

## Milestone Progress

- **Milestone 1:** Repository structure, infrastructure, FastAPI health endpoint, PostgreSQL schema/SQLAlchemy models, Next.js control-room shell, and initial tests.
