# Model Assumptions & Data Provenance

1. **Study Location:** Bengaluru, India (`12.9716° N, 77.5946° E`) is used as a motivating meteorological reference via Open-Meteo / NASA POWER. It is **not** a representation of real BESCOM/utility feeder topology.
2. **Electrical Network:** Based on documented IEEE distribution test feeders (e.g., IEEE 33-bus) simulated in `pandapower`.
3. **Demand Model:** Zone demand `D_z(t) = B_z(t) + epsilon_z(t) + E_z(t)` using an AR(1) temporally correlated stochastic process (`epsilon_{t+1} = rho * epsilon_t + sigma * xi_t`), separated into residential, commercial, and industrial profiles.
4. **Solar Model:** `P_solar(t) = P_rated * (G(t) / G_STC) * eta(t)` with cloud attenuation, temperature derating, and strict `[0, P_rated]` bounds.
5. **Storage & EV:** Energy-conserving equations; battery SOC never exits `[SOC_min, SOC_max]`, and EV charging halts at departure or target energy.
6. **Synthetic Labelling:** All synthetic events, synthetic demand curves, and estimated health scores are explicitly tagged with provenance (`measured`, `modelled`, `forecast`, `synthetic`).
