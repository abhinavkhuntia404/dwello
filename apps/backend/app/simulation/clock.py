from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

SUPPORTED_SPEEDS = (1, 5, 10, 30, 60)
SUBSYSTEM_NAMES = ("demand", "events", "weather", "ev", "assets")


def derive_subsystem_seed(master_seed: int, subsystem: str) -> int:
    """Derive a deterministic 64-bit seed for an independent subsystem."""
    digest = hashlib.sha256(f"{master_seed}:{subsystem}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


@dataclass
class SimulationClock:
    """Backend-owned fixed-step simulation clock with independent subsystem RNGs."""

    master_seed: int
    tick_duration_ms: int = 1000
    speed_multiplier: int = 1
    tick: int = 0
    simulated_origin: datetime = field(
        default_factory=lambda: datetime(2026, 11, 27, 6, 0, 0, tzinfo=timezone.utc)
    )
    status: str = "created"  # created | running | paused
    behind_ms: float = 0.0
    rngs: dict[str, random.Random] = field(init=False)

    def __post_init__(self) -> None:
        if self.speed_multiplier not in SUPPORTED_SPEEDS:
            raise ValueError(f"Unsupported speed multiplier: {self.speed_multiplier}")
        self._init_rngs()

    def _init_rngs(self) -> None:
        self.rngs = {
            name: random.Random(derive_subsystem_seed(self.master_seed, name))
            for name in SUBSYSTEM_NAMES
        }

    @property
    def simulated_time(self) -> datetime:
        return self.simulated_origin + timedelta(milliseconds=self.tick * self.tick_duration_ms)

    def advance(self) -> int:
        """Advance exactly one fixed simulation tick."""
        self.tick += 1
        return self.tick

    def set_speed(self, speed: int) -> None:
        if speed not in SUPPORTED_SPEEDS:
            raise ValueError(f"Speed must be one of {SUPPORTED_SPEEDS}")
        self.speed_multiplier = speed

    def reset(self) -> None:
        self.tick = 0
        self.status = "paused"
        self.behind_ms = 0.0
        self._init_rngs()

    def snapshot_state(self) -> dict[str, Any]:
        return {
            "master_seed": self.master_seed,
            "tick_duration_ms": self.tick_duration_ms,
            "speed_multiplier": self.speed_multiplier,
            "tick": self.tick,
            "simulated_origin": self.simulated_origin.isoformat(),
            "status": self.status,
            "rng_states": {
                name: repr(rng.getstate()) for name, rng in self.rngs.items()
            },
        }

    def restore_state(self, snapshot: dict[str, Any]) -> None:
        import ast

        self.master_seed = int(snapshot["master_seed"])
        self.tick_duration_ms = int(snapshot["tick_duration_ms"])
        self.speed_multiplier = int(snapshot["speed_multiplier"])
        self.tick = int(snapshot["tick"])
        self.simulated_origin = datetime.fromisoformat(snapshot["simulated_origin"])
        self.status = str(snapshot.get("status", "paused"))
        self.behind_ms = 0.0
        self._init_rngs()
        rng_states = snapshot.get("rng_states", {})
        for name, state_repr in rng_states.items():
            if name in self.rngs:
                self.rngs[name].setstate(ast.literal_eval(state_repr))
