"""Passive append-only experiment logger. No agent or world references."""
from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from pathlib import Path


@dataclass(frozen=True)
class Event:
    seed: int
    condition: str
    mission: int
    environment: str
    turn: int
    agent: str
    action: str
    local_action: str
    exploratory: bool
    channel_open: bool
    shared_observations_before: int
    private_observations_before: int
    probability: float
    local_probability: float
    expected_delta: float
    success: bool
    reward: float
    contribution: float
    belief_before: float
    belief_after: float


class Observer:
    def __init__(self, path: Path):
        self.path = path
        self._file = None

    def __enter__(self) -> Observer:
        self._file = self.path.open("x", encoding="utf-8")
        return self

    def record(self, event: Event) -> None:
        if self._file is None:
            raise RuntimeError("Observer is not open")
        self._file.write(json.dumps(asdict(event), sort_keys=True, allow_nan=False) + "\n")

    def __exit__(self, *_: object) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
