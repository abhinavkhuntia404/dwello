# DWELLO API Specification

All REST endpoints are prefixed with `/api/v1`.

## Health & System
- `GET /api/v1/health` — Service health, database connectivity, and version metadata.

## Simulation Lifecycle (Milestone 2+)
- `POST /api/v1/simulations` — Create simulation
- `GET /api/v1/simulations` — List simulations
- `GET /api/v1/simulations/{id}` — Get simulation state
- `POST /api/v1/simulations/{id}/start` — Start simulation clock
- `POST /api/v1/simulations/{id}/pause` — Pause simulation clock
- `POST /api/v1/simulations/{id}/resume` — Resume simulation clock
- `POST /api/v1/simulations/{id}/step` — Advance one tick
- `POST /api/v1/simulations/{id}/reset` — Reset simulation
- `POST /api/v1/simulations/{id}/checkpoint` — Save checkpoint
- `POST /api/v1/simulations/{id}/restore` — Restore checkpoint

## WebSocket
- `WS /api/v1/ws/simulations/{simulation_id}` — Compact state delta stream (`simulation.tick`, `city.state`, `weather.update`, `asset.update`, `grid.state`, `agent.status`, `agent.message`, `forecast.update`, `automation.decision`, `constraint.violation`, `twin.version`, `simulation.error`).
