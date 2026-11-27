# DWELLO Experiments

Benchmark experiments compare three controllers under identical random seeds and environmental conditions:
- `baseline`: No intelligent optimization
- `centralized`: Conventional centralized Pyomo/HiGHS optimizer
- `multi_agent`: DWELLO coordinated adaptive multi-agent optimizer

Scenarios include normal operation, sudden temperature rise, cloud cover / solar drop, high EV demand, battery unavailability, commercial demand spike, persistent behavioural drift, simultaneous disturbances, forecast error / missing weather, and network capacity constraints.
