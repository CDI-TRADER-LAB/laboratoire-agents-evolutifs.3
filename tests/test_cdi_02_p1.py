"""Verify the frozen campaign plan and analysis without running the full campaign."""
from collections import Counter
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from simulations import cdi_02_p1 as p1


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.output = Path(cls.tmp.name) / "smoke"
        cls.rows = p1.execute(cls.output, smoke=True)

    def test_exact_full_plan_not_executed(self):
        plan = p1.plan()
        self.assertEqual(len(plan), 1800)
        self.assertEqual(len(set(plan)), 1800)
        self.assertEqual(len(p1.SEEDS), 20)
        self.assertNotIn(0, p1.SEEDS)
        self.assertTrue(set(p1.SEEDS).isdisjoint(p1.SMOKE_SEEDS))
        counts = Counter((c, e) for _, c, _, e in plan)
        for condition in p1.motor.CONDITIONS:
            self.assertEqual(counts[condition, "mixte"], 300)
            for e in p1.OTHER_ENVIRONMENTS:
                self.assertEqual(counts[condition, e], 75)

    def test_matched_schedule_per_seed(self):
        for seed in p1.SEEDS:
            schedule = p1.schedule(seed)
            self.assertEqual(len(schedule), 30)
            self.assertEqual(schedule[:15], ("mixte",) * 15)
            self.assertNotIn("mixte", schedule[15:])
            self.assertEqual(set(schedule[15:]), set(p1.OTHER_ENVIRONMENTS))

    def test_smoke_volume_and_manifest(self):
        self.assertEqual(len(self.rows), 30)
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["mode"], "smoke")
        self.assertEqual(manifest["mission_count"], 30)
        self.assertEqual(set(manifest["source_sha256"]), {
            "simulations/cdi_02_p0.py", "evolution/observer.py", "evolution/memory.py",
            "simulations/cdi_02_p1.py"})
        total = sum(len(p.read_text().splitlines()) for p in self.output.rglob("events.jsonl"))
        self.assertEqual(total, 2700)
        self.assertEqual(json.loads((self.output / "COMPLETE.json").read_text())["actions"], 2700)

    def test_fresh_memory_per_seed_condition_and_no_mix(self):
        for seed in p1.SMOKE_SEEDS:
            for c in p1.motor.CONDITIONS:
                rows = [r for r in self.rows if r["seed"] == seed and r["condition"] == c]
                self.assertEqual(rows[0]["private_before"], 0)
                self.assertEqual(rows[0]["shared_before"], 0)
                self.assertEqual(rows[-1]["private_after"], 450)
                self.assertEqual(rows[-1]["shared_after"], 450 if c == "memoire_partagee" else 0)

    def test_manifest_and_result_files_reproducible(self):
        other = Path(self.tmp.name) / "repeat"
        self.assertEqual(self.rows, p1.execute(other, smoke=True))
        for path in self.output.rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (other / path.relative_to(self.output)).read_bytes())

    def test_bootstrap_seed_blocks_not_missions(self):
        self.assertEqual(p1.bootstrap_ci([0] * 20), (0, 0))
        self.assertEqual(p1.bootstrap_ci([2] * 20), (2, 2))
        a = [-1, 0, 1, 4]
        self.assertEqual(p1.bootstrap_ci(a), p1.bootstrap_ci(a))
        self.assertLessEqual(p1.bootstrap_ci(a)[0], 1)
        self.assertGreaterEqual(p1.bootstrap_ci(a)[1], 1)

    def test_full_analysis_with_synthetic_data_only(self):
        rows = []
        offsets = {"isoles": 0, "communication_temporaire": -1, "memoire_partagee": 2}
        exposures = {"isoles": 0, "communication_temporaire": 36, "memoire_partagee": 90}
        for seed, condition, mission, environment in p1.plan():
            shared = condition == "memoire_partagee"
            rows.append(dict(seed=seed, condition=condition, mission=mission, environment=environment,
                score=50 + offsets[condition] + seed / 100, successes=75, failures=15,
                private_before=(mission-1)*90, private_after=mission*90,
                shared_before=(mission-1)*90 if shared else 0, shared_after=mission*90 if shared else 0,
                collective_exposures=exposures[condition], influenced_actions=0,
                positive_transfers=0, negative_transfers=0))
        scores, effects, by_environment = p1.analyze(rows)
        self.assertEqual(len(scores), 20)
        self.assertEqual(len(by_environment), 15)
        primary = effects[0]
        self.assertEqual(primary["contrast"], "C-A")
        self.assertEqual(primary["status"], "primary")
        self.assertEqual(primary["paired_seeds"], 20)
        self.assertAlmostEqual(primary["mean_delta"], 2)
        self.assertAlmostEqual(primary["ci95_low"], 2)
        self.assertAlmostEqual(primary["ci95_high"], 2)
        self.assertAlmostEqual(effects[1]["mean_delta"], -1)
        self.assertAlmostEqual(effects[2]["mean_delta"], 3)

    def test_observer_neutral_across_seed_blocks(self):
        other = Path(self.tmp.name) / "silent"
        self.assertEqual(self.rows, p1.execute(other, smoke=True, observe=False))
        self.assertFalse(any(other.rglob("events.jsonl")))

    def test_missing_and_duplicate_rows_rejected(self):
        with self.assertRaises(ValueError):
            p1.validate_rows(self.rows[:-1], smoke=True)
        with self.assertRaises(ValueError):
            p1.validate_rows([*self.rows[:-1], self.rows[0]], smoke=True)

    def test_smoke_no_inferential_interval(self):
        with (self.output / "paired_effects.csv").open(newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["status"] == "smoke_non_inferential" and not r["ci95_low"]
                            and not r["ci95_high"] for r in rows))

    def test_output_protection(self):
        with self.assertRaises(FileExistsError):
            p1.execute(self.output, smoke=True)


if __name__ == "__main__":
    unittest.main()
