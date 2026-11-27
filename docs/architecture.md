# DWELLO Architecture

## System Layers

DWELLO is structured as a modular monolith with strict separation of concerns:

1. **External Data Layer (`weather/`, `data/`)**
   - Fetches and caches Open-Meteo and NASA POWER observations/forecasts.
   - Stores retrieval timestamp, source, units, timezone, and license/attribution.
   - Never mixes sampling frequencies silently; provides deterministic fallback when offline.

2. **DWELLO Simulation Core (`simulation/`, `environment/`, `city/`, `demand/`, `renewable/`, `storage/`, `ev/`, `grid/`)**
   - Backend-owned fixed-step simulation clock (default: 1 simulated second per tick).
   - Independent seeded RNGs per subsystem for reproducibility.
   - `pandapower` distribution feeder model (IEEE 33-bus benchmark) for AC power-flow validation.

3. **Digital Twin (`digital_twin/`)**
   - **Physical model:** Buses, lines, transformers, loads, solar, batteries, EV stations. Immutable to behavioural calibration.
   - **Behavioural model:** Zone demand profiles, weather sensitivity, drift detection, and holdout-validated model versioning.

4. **Intelligence Layer (`agents/`, `forecasting/`)**
   - Typed, structured message-passing between specialized agents: Weather, Demand, Solar, Behaviour, EV, Storage, Grid Health, Optimization, and Supervisor.
   - Calibrated confidence metrics; no fabricated natural-language reasoning.

5. **Automation & Safety (`optimization/`, `automation/`)**
   - Modes: `AUTONOMOUS`, `MANUAL`, `OBSERVE_ONLY`, `EMERGENCY_SIMULATION`.
   - Pyomo + HiGHS multi-objective optimization subject to power balance, voltage, thermal, SOC, and EV departure constraints.
   - Deterministic constraint validation and safe fallback controller.

6. **Presentation Layer (`apps/frontend/`)**
   - Next.js + TypeScript engineering control room (`warm ivory` / `deep graphite` design system).
   - Shared entity IDs between City Twin and Engineering Grid Explorer.
   - WebSocket delta streaming with snapshot recovery.
