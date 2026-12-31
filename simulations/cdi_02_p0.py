"""CDI-02-P0: 15 matched missions, no network, no trading, standard library only."""
from __future__ import annotations

import argparse
import csv
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import random

from evolution.memory import (ACTIONS, ALPHA, EXPLORATION_RATE, Memory, choose, empty_collective,
                              read_checkpoint, write_checkpoint)
from evolution.observer import Event, Observer

VERSION = "CDI-02-P0/1"
CONDITIONS = ("isoles", "communication_temporaire", "memoire_partagee")
SKILLS = {
    "Explorateur": dict(zip(ACTIONS, (0.90, 0.25, 0.20))),
    "Analyste": dict(zip(ACTIONS, (0.25, 0.90, 0.25))),
    "Constructeur": dict(zip(ACTIONS, (0.20, 0.25, 0.90))),
}
SCENARIOS = {
    "mixte": (0.85, 0.85, 0.85),
    "abondant": (0.65, 0.70, 1.00),
    "rare": (1.00, 0.95, 0.55),
    "disperse": (1.00, 0.80, 0.75),
    "instable": (0.90, 1.00, 0.65),
}
ROUNDS = 30
TRANSFER_THRESHOLD = 0.02


def draw(seed: int, *coordinates: object) -> float:
    """Random-access stream: keys exclude condition and iteration order."""
    key = json.dumps([seed, *coordinates], separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(key.encode()).digest()
    return random.Random(int.from_bytes(digest, "big")).random()


def environment_at(seed: int, mission: int, turn: int, name: str) -> dict[str, float]:
    base = dict(zip(ACTIONS, SCENARIOS[name]))
    if name == "instable":
        for action in ACTIONS:
            fluctuation = 0.6 + 0.8 * draw(seed, mission, turn, action, "environment")
            base[action] = min(1.0, base[action] * fluctuation)
    return base


def probability(agent: str, action: str, environment: dict[str, float]) -> float:
    # Beliefs/memory never enter the true outcome model.
    return max(0.05, min(0.95, 0.80 * SKILLS[agent][action] + 0.20 * environment[action]))


def expected_contribution(p: float, env_weight: float) -> float:
    # Mean success reward 0.825; mean failure reward 0.20.
    return (p * 0.825 + (1 - p) * 0.20) * env_weight


def channel_open(condition: str, turn: int) -> bool:
    return condition == "memoire_partagee" or (
        condition == "communication_temporaire" and turn % 5 in (0, 1)
    )


def run_mission(seed: int, condition: str, mission: int, environment_name: str,
                private: dict[str, Memory], collective: Memory | None,
                observer: Observer | None) -> dict:
    if condition not in CONDITIONS:
        raise ValueError("Unknown condition")
    if (collective is not None) != (condition == "memoire_partagee"):
        raise ValueError("Wrong collective state")
    initial_private = sum(m.observations for m in private.values())
    initial_shared = collective.observations if collective else 0
    temporary = None
    score = 0.0
    successes = influence = positive = negative = exposed = rounds_ok = 0
    contributions = dict.fromkeys(SKILLS, 0.0)
    agent_successes = dict.fromkeys(SKILLS, 0)
    counts = dict.fromkeys(ACTIONS, 0)
    for turn in range(ROUNDS):
        env = environment_at(seed, mission, turn, environment_name)
        active = channel_open(condition, turn)
        if condition == "communication_temporaire":
            if turn % 5 == 0:
                temporary = empty_collective()
            elif not active:
                temporary = None
        shared = collective if condition == "memoire_partagee" else temporary if active else None
        # All decisions see the same start-of-turn collective snapshot.
        pending = []
        turn_score = 0.0
        for name in SKILLS:
            memory = private[name]
            explore = draw(seed, mission, turn, name, "explore")
            explore_action = ACTIONS[int(draw(seed, mission, turn, name, "explore_action") * len(ACTIONS))]
            local = choose(memory, None, explore, explore_action)
            action = choose(memory, shared, explore, explore_action)
            p = probability(name, action, env)
            p_local = probability(name, local, env)
            delta = expected_contribution(p, env[action]) - expected_contribution(p_local, env[local])
            success = draw(seed, mission, turn, name, action, "outcome") < p
            u = draw(seed, mission, turn, name, action, "reward")
            reward = 0.65 + 0.35 * u if success else 0.40 * u
            before, n_before = memory.values[action], memory.observations
            memory.learn(action, reward)
            contribution = reward * env[action]
            pending.append((action, reward))
            successes += int(success)
            agent_successes[name] += int(success)
            exposed += int(shared is not None)
            changed = action != local
            influence += int(changed)
            negative += int(changed and delta < -TRANSFER_THRESHOLD)
            positive += int(changed and delta > TRANSFER_THRESHOLD)
            counts[action] += 1
            contributions[name] += contribution
            turn_score += contribution
            if observer is not None:
                observer.record(Event(
                    seed, condition, mission, environment_name, turn + 1, name,
                    action, local, explore < EXPLORATION_RATE, active,
                    shared.observations if shared else 0, n_before,
                    p, p_local, delta, success, reward, contribution,
                    before, memory.values[action],
                ))
        # Only completed outcomes can be exchanged, after every agent chose.
        if shared is not None:
            for action, reward in pending:
                shared.learn(action, reward)
        score += turn_score
        rounds_ok += int(turn_score >= 1.5)
    return {
        "seed": seed, "condition": condition, "mission": mission,
        "environment": environment_name, "score": round(score, 6),
        "successful_rounds": rounds_ok, "successes": successes,
        "failures": ROUNDS * len(SKILLS) - successes,
        "collective_exposures": exposed, "influenced_actions": influence,
        "positive_transfers": positive, "negative_transfers": negative,
        "private_before": initial_private,
        "private_after": sum(m.observations for m in private.values()),
        "shared_before": initial_shared,
        "shared_after": collective.observations if collective else 0,
        **{f"action_{a}": n for a, n in counts.items()},
        **{f"score_{a}": round(v, 6) for a, v in contributions.items()},
        **{f"successes_{a}": v for a, v in agent_successes.items()},
    }


def save_csv(path: Path, rows: list[dict]) -> None:
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    result = []
    for condition in CONDITIONS:
        group = [r for r in rows if r["condition"] == condition]
        result.append({
            "condition": condition, "missions": len(group),
            "mean_score": round(sum(r["score"] for r in group) / len(group), 6),
            "successes": sum(r["successes"] for r in group),
            "failures": sum(r["failures"] for r in group),
            "collective_exposures": sum(r["collective_exposures"] for r in group),
            "influenced_actions": sum(r["influenced_actions"] for r in group),
            "positive_transfers": sum(r["positive_transfers"] for r in group),
            "negative_transfers": sum(r["negative_transfers"] for r in group),
            "final_private_observations": group[-1]["private_after"],
            "final_shared_observations": group[-1]["shared_after"],
        })
    return result


def run_campaign(seed: int, output: Path, observe: bool = True) -> list[dict]:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("Use a new empty output directory; no overwriting")
    manifest = {"version": VERSION, "seed": seed, "conditions": list(CONDITIONS),
                "scenarios": list(SCENARIOS), "scenario_weights": SCENARIOS,
                "rounds": ROUNDS, "agents": SKILLS,
                "learning_rate": ALPHA, "exploration_rate": EXPLORATION_RATE,
                "transfer_threshold": TRANSFER_THRESHOLD,
                "observer_enabled": observe}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8")
    rows = []
    with Observer(output / "events.jsonl") if observe else nullcontext(None) as observer:
        for condition in CONDITIONS:
            private = {name: Memory(skills.copy()) for name, skills in SKILLS.items()}
            collective = empty_collective() if condition == "memoire_partagee" else None
            for mission, environment_name in enumerate(SCENARIOS, 1):
                row = run_mission(seed, condition, mission, environment_name, private, collective, observer)
                rows.append(row)
                checkpoint = output / "checkpoints" / condition / f"mission-{mission:02}.json"
                write_checkpoint(checkpoint, condition, mission, private, collective)
                # Reconstruct fresh in-memory objects from disk at each boundary.
                private, collective = read_checkpoint(checkpoint, condition, mission, tuple(SKILLS))
    save_csv(output / "missions.csv", rows)
    save_csv(output / "summary.csv", summarize(rows))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, default=Path("results/cdi_02_p0"))
    args = parser.parse_args()
    rows = run_campaign(args.seed, args.output)
    print(f"{VERSION}: {len(rows)} missions, {len(rows) * ROUNDS} tours, "
          f"{len(rows) * ROUNDS * len(SKILLS)} actions")
    for row in summarize(rows):
        print(json.dumps(row, ensure_ascii=False))
    print(f"Résultats: {args.output}")


if __name__ == "__main__":
    main()
