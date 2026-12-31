"""CDI-02-P1: preplanned matched campaign built on the unchanged P0 motor."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import random
from statistics import mean, stdev
import sys

from evolution.memory import Memory, empty_collective, read_checkpoint, write_checkpoint
from evolution.observer import Observer
from simulations import cdi_02_p0 as motor

VERSION = "CDI-02-P1/1"
SEEDS = tuple(range(101, 121))  # Seed 0 was the pilot; kept out of this campaign.
SMOKE_SEEDS = (999, 1000)
OTHER_ENVIRONMENTS = ("abondant", "rare", "disperse", "instable")
BOOTSTRAP_SEED = 21022027
BOOTSTRAP_REPLICATES = 10000
CONTRASTS = (
    ("C-A", "memoire_partagee", "isoles", "primary"),
    ("B-A", "communication_temporaire", "isoles", "secondary"),
    ("C-B", "memoire_partagee", "communication_temporaire", "secondary"),
)


def schedule(seed: int, smoke: bool = False) -> tuple[str, ...]:
    if smoke:
        return tuple(motor.SCENARIOS)
    # First 15 mixed; then 15 cycles over 4 contexts, rotated by seed.
    return ("mixte",) * 15 + tuple(
        OTHER_ENVIRONMENTS[(seed + i) % 4] for i in range(15)
    )


def plan(smoke: bool = False) -> list[tuple[int, str, int, str]]:
    seeds = SMOKE_SEEDS if smoke else SEEDS
    return [(seed, condition, mission, environment)
            for seed in seeds for condition in motor.CONDITIONS
            for mission, environment in enumerate(schedule(seed, smoke), 1)]


def validate_rows(rows: list[dict], smoke: bool = False) -> None:
    expected = set(plan(smoke))
    actual = [(r["seed"], r["condition"], r["mission"], r["environment"]) for r in rows]
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("Missing, duplicate or unplanned mission")
    actions = motor.ROUNDS * len(motor.SKILLS)
    for r in rows:
        number = r["mission"]
        if r["successes"] + r["failures"] != actions:
            raise ValueError("Unexpected action volume")
        if (r["private_before"], r["private_after"]) != ((number - 1) * actions, number * actions):
            raise ValueError("Invalid private memory transition")
        collective = r["condition"] == "memoire_partagee"
        shared = ((number - 1) * actions, number * actions) if collective else (0, 0)
        if (r["shared_before"], r["shared_after"]) != shared:
            raise ValueError("Invalid shared memory transition")
        if not 0 <= r["influenced_actions"] <= r["collective_exposures"] <= actions:
            raise ValueError("Invalid influence counters")
        if r["positive_transfers"] + r["negative_transfers"] > r["influenced_actions"]:
            raise ValueError("Invalid transfer counters")
        expected_exposure = {"isoles": 0, "communication_temporaire": 36,
                             "memoire_partagee": 90}[r["condition"]]
        if r["collective_exposures"] != expected_exposure:
            raise ValueError("Channel schedule mismatched")


def quantile(sorted_values: list[float], q: float) -> float:
    x = q * (len(sorted_values) - 1)
    lo = int(x)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (x - lo) * (sorted_values[hi] - sorted_values[lo])


def bootstrap_ci(deltas: list[float]) -> tuple[float, float]:
    """Resample whole paired seed differences, not dependent missions."""
    if len(deltas) < 2:
        raise ValueError("At least two independent seed blocks required")
    rng = random.Random(BOOTSTRAP_SEED)
    distribution = sorted(mean(rng.choices(deltas, k=len(deltas)))
                          for _ in range(BOOTSTRAP_REPLICATES))
    return quantile(distribution, .025), quantile(distribution, .975)


def analyze(rows: list[dict], smoke: bool = False) -> tuple[list[dict], list[dict], list[dict]]:
    validate_rows(rows, smoke)
    seeds = SMOKE_SEEDS if smoke else SEEDS
    cells: dict[tuple[int, str], list[dict]] = defaultdict(list)
    by_environment: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        cells[r["seed"], r["condition"]].append(r)
        by_environment[r["condition"], r["environment"]].append(r)
    seed_scores = {(seed, c): mean(r["score"] for r in cells[seed, c])
                   for seed in seeds for c in motor.CONDITIONS}
    seed_table = [
        {"seed": seed, "score_A": seed_scores[seed, "isoles"],
         "score_B": seed_scores[seed, "communication_temporaire"],
         "score_C": seed_scores[seed, "memoire_partagee"],
         "delta_C_A": seed_scores[seed, "memoire_partagee"] - seed_scores[seed, "isoles"],
         "delta_B_A": seed_scores[seed, "communication_temporaire"] - seed_scores[seed, "isoles"],
         "delta_C_B": seed_scores[seed, "memoire_partagee"] - seed_scores[seed, "communication_temporaire"]}
        for seed in seeds
    ]
    effects = []
    for label, experimental, control, status in CONTRASTS:
        deltas = [seed_scores[seed, experimental] - seed_scores[seed, control] for seed in seeds]
        lo, hi = bootstrap_ci(deltas) if not smoke else (None, None)
        effects.append({
            "contrast": label, "status": "smoke_non_inferential" if smoke else status,
            "paired_seeds": len(deltas), "mean_delta": mean(deltas), "sd_delta": stdev(deltas),
            "ci95_low": lo, "ci95_high": hi,
            "positive_seed_blocks": sum(x > 0 for x in deltas),
            "zero_seed_blocks": sum(x == 0 for x in deltas),
            "negative_seed_blocks": sum(x < 0 for x in deltas),
        })
    environment_table = []
    for (condition, environment), batch in sorted(by_environment.items()):
        environment_table.append({
            "condition": condition, "environment": environment, "missions": len(batch),
            "mean_score": mean(r["score"] for r in batch),
            "successes": sum(r["successes"] for r in batch),
            "failures": sum(r["failures"] for r in batch),
            "exposures": sum(r["collective_exposures"] for r in batch),
            "influenced": sum(r["influenced_actions"] for r in batch),
            "positive_transfers": sum(r["positive_transfers"] for r in batch),
            "negative_transfers": sum(r["negative_transfers"] for r in batch),
        })
    return seed_table, effects, environment_table


def motor_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    paths = ("simulations/cdi_02_p0.py", "evolution/memory.py", "evolution/observer.py",
             "simulations/cdi_02_p1.py")
    return {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}


def execute(output: Path, smoke: bool = False, observe: bool = True) -> list[dict]:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("Output must be new or empty")
    seeds = SMOKE_SEEDS if smoke else SEEDS
    manifest = {
        "version": VERSION, "mode": "smoke" if smoke else "full",
        "motor_version": motor.VERSION, "source_sha256": motor_hashes(),
        "python": sys.version.split()[0], "seeds": seeds, "conditions": motor.CONDITIONS,
        "rounds": motor.ROUNDS, "agents": motor.SKILLS,
        "scenario_weights": motor.SCENARIOS, "learning_rate": motor.ALPHA,
        "exploration_rate": motor.EXPLORATION_RATE,
        "transfer_threshold": motor.TRANSFER_THRESHOLD,
        "bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "contrasts": CONTRASTS, "observer_enabled": observe,
        "schedule": {str(seed): schedule(seed, smoke) for seed in seeds},
        "statistical_unit": "paired_seed_block", "mission_count": len(plan(smoke)),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8")
    rows = []
    for seed in seeds:
        seed_dir = output / f"seed-{seed}"
        seed_dir.mkdir()
        with Observer(seed_dir / "events.jsonl") if observe else nullcontext(None) as observer:
            for condition in motor.CONDITIONS:
                private = {name: Memory(skills.copy()) for name, skills in motor.SKILLS.items()}
                collective = empty_collective() if condition == "memoire_partagee" else None
                for mission, environment in enumerate(schedule(seed, smoke), 1):
                    rows.append(motor.run_mission(seed, condition, mission, environment,
                                                  private, collective, observer))
                    cp = seed_dir / "checkpoints" / condition / f"mission-{mission:02}.json"
                    write_checkpoint(cp, condition, mission, private, collective)
                    private, collective = read_checkpoint(cp, condition, mission, tuple(motor.SKILLS))
    seed_table, effects, environments = analyze(rows, smoke)
    motor.save_csv(output / "missions.csv", rows)
    motor.save_csv(output / "paired_seed_scores.csv", seed_table)
    motor.save_csv(output / "paired_effects.csv", effects)
    motor.save_csv(output / "environment_summary.csv", environments)
    (output / "COMPLETE.json").write_text(json.dumps({"missions": len(rows),
        "rounds": len(rows) * motor.ROUNDS, "actions": len(rows) * motor.ROUNDS * len(motor.SKILLS)},
        sort_keys=True) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--describe", action="store_true", help="Show full schedule; execute nothing")
    mode.add_argument("--smoke", action="store_true", help="30 technical missions, separate seeds")
    mode.add_argument("--run-full", action="store_true", help="Explicit 1800-mission campaign")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.describe:
        rows = plan()
        counts = Counter((c, env) for _, c, _, env in rows)
        print(f"{VERSION}: {len(SEEDS)} paired seed blocks, {len(rows)} missions")
        for (c, e), n in sorted(counts.items()):
            print(f"{c:24} {e:10} {n:4}")
        return
    if args.output is None:
        parser.error("--output is required for execution")
    rows = execute(args.output, smoke=args.smoke)
    print(f"{VERSION}: {len(rows)} missions completed. Output: {args.output}")
    print("Smoke test, no scientific inference." if args.smoke else "Full preregistered campaign.")


if __name__ == "__main__":
    main()
