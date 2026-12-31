"""CDI-02-P0: memories are data, not access to the world or observer."""
from __future__ import annotations

import json
from pathlib import Path
from dataclasses import dataclass, field, asdict

ACTIONS = ("observation", "analysis", "construction")
ALPHA = 0.08
EXPLORATION_RATE = 0.12


@dataclass
class Memory:
    values: dict[str, float]
    counts: dict[str, int] = field(default_factory=lambda: dict.fromkeys(ACTIONS, 0))

    def learn(self, action: str, reward: float) -> None:
        if action not in ACTIONS or not 0 <= reward <= 1:
            raise ValueError("Invalid experience")
        self.values[action] += ALPHA * (reward - self.values[action])
        self.counts[action] += 1

    @property
    def observations(self) -> int:
        return sum(self.counts.values())

    def snapshot(self) -> dict:
        return asdict(self)

    @classmethod
    def restore(cls, data: dict) -> Memory:
        if set(data["values"]) != set(ACTIONS) or set(data["counts"]) != set(ACTIONS):
            raise ValueError("Invalid memory keys")
        if any(not 0 <= v <= 1 for v in data["values"].values()):
            raise ValueError("Invalid memory value")
        if any(type(n) is not int or n < 0 for n in data["counts"].values()):
            raise ValueError("Invalid memory count")
        return cls(dict(data["values"]), dict(data["counts"]))


def empty_collective() -> Memory:
    return Memory(dict.fromkeys(ACTIONS, 0.5))


def choose(private: Memory, collective: Memory | None, exploration: float,
           exploratory_action: str) -> str:
    """Same exploration draw for local and collective counterfactual."""
    if exploration < EXPLORATION_RATE:
        return exploratory_action
    scores = private.values.copy()
    if collective is not None:
        for action in ACTIONS:
            weight = 0.30 * min(1.0, collective.counts[action] / 10)
            scores[action] = (1 - weight) * scores[action] + weight * collective.values[action]
    return max(ACTIONS, key=scores.__getitem__)


def write_checkpoint(path: Path, condition: str, mission: int,
                     private: dict[str, Memory], collective: Memory | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"schema": 1, "condition": condition, "mission": mission,
            "private": {name: m.snapshot() for name, m in private.items()},
            "collective": collective.snapshot() if collective else None}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_checkpoint(path: Path, condition: str, mission: int,
                    expected_agents: tuple[str, ...]) -> tuple[dict[str, Memory], Memory | None]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data["schema"], data["condition"], data["mission"]) != (1, condition, mission):
        raise ValueError("Checkpoint belongs to another condition or mission")
    if set(data["private"]) != set(expected_agents):
        raise ValueError("Invalid agent identities")
    private = {name: Memory.restore(data["private"][name]) for name in expected_agents}
    shared = Memory.restore(data["collective"]) if data["collective"] is not None else None
    if (shared is not None) != (condition == "memoire_partagee"):
        raise ValueError("Collective memory policy violated")
    return private, shared
