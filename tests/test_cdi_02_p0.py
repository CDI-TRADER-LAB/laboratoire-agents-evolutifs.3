"""Contract tests for the pilot, independent of the legacy trading tests."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evolution.memory import ACTIONS, Memory, choose, empty_collective, read_checkpoint
from evolution.observer import Event
from simulations import cdi_02_p0 as pilot


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.out = cls.root / "first"
        cls.rows = pilot.run_campaign(0, cls.out)
        cls.events = [json.loads(line) for line in (cls.out / "events.jsonl").read_text().splitlines()]

    def test_exact_pilot_volume_and_scenarios(self):
        self.assertEqual(len(self.rows), 15)
        self.assertEqual(len(self.events), 1350)
        self.assertEqual(len({(e["condition"], e["mission"], e["turn"], e["agent"])
                              for e in self.events}), 1350)
        for condition in pilot.CONDITIONS:
            rows = [r for r in self.rows if r["condition"] == condition]
            self.assertEqual([r["environment"] for r in rows], list(pilot.SCENARIOS))
            self.assertEqual([r["mission"] for r in rows], list(range(1, 6)))
            self.assertTrue(all(r["successes"] + r["failures"] == 90 for r in rows))

    def test_private_memory_survives_disk_boundaries(self):
        for row in self.rows:
            mission, condition = row["mission"], row["condition"]
            self.assertEqual(row["private_before"], (mission - 1) * 90)
            self.assertEqual(row["private_after"], mission * 90)
            checkpoint = self.out / "checkpoints" / condition / f"mission-{mission:02}.json"
            memories, collective = read_checkpoint(checkpoint, condition, mission, tuple(pilot.SKILLS))
            self.assertTrue(all(m.observations == mission * 30 for m in memories.values()))
            if condition == "memoire_partagee":
                self.assertEqual(collective.observations, mission * 90)
                self.assertEqual(row["shared_before"], (mission - 1) * 90)
            else:
                self.assertIsNone(collective)
                self.assertEqual(row["shared_before"], 0)
                self.assertEqual(row["shared_after"], 0)

    def test_channels_exactly_match_policies(self):
        for e in self.events:
            t, condition = e["turn"] - 1, e["condition"]
            if condition == "isoles":
                self.assertFalse(e["channel_open"])
                self.assertEqual(e["shared_observations_before"], 0)
                self.assertEqual(e["action"], e["local_action"])
            elif condition == "communication_temporaire":
                self.assertEqual(e["channel_open"], t % 5 in (0, 1))
                self.assertEqual(e["shared_observations_before"], 3 if t % 5 == 1 else 0)
            else:
                self.assertTrue(e["channel_open"])
                self.assertEqual(e["shared_observations_before"], 90 * (e["mission"] - 1) + 3 * t)
        expected = {"isoles": 0, "communication_temporaire": 36, "memoire_partagee": 90}
        for row in self.rows:
            self.assertEqual(row["collective_exposures"], expected[row["condition"]])

    def test_collective_can_change_choice_but_not_exploration(self):
        local = Memory(dict(zip(ACTIONS, (0.60, 0.58, 0.10))))
        shared = empty_collective()
        shared.values.update(observation=0.1, analysis=0.99)
        shared.counts.update(observation=10, analysis=10)
        self.assertEqual(choose(local, None, 0.9, "construction"), "observation")
        self.assertEqual(choose(local, shared, 0.9, "construction"), "analysis")
        self.assertEqual(choose(local, shared, 0.01, "construction"), "construction")
        self.assertEqual(choose(local, None, 0.01, "construction"), "construction")

    def test_controlled_nonzero_transfer_in_real_mission(self):
        private = {name: Memory(dict(zip(ACTIONS, (0.60, 0.58, 0.10))))
                   for name in pilot.SKILLS}
        shared = empty_collective()
        shared.values.update(observation=0.1, analysis=0.99)
        shared.counts.update(observation=10, analysis=10)
        result = pilot.run_mission(0, "memoire_partagee", 1, "mixte", private, shared, None)
        self.assertGreater(result["influenced_actions"], 0)
        self.assertGreater(result["positive_transfers"], 0)
        self.assertGreater(result["negative_transfers"], 0)
        self.assertLessEqual(result["positive_transfers"] + result["negative_transfers"],
                             result["influenced_actions"])

    def test_influence_metrics_are_counterfactual(self):
        for r in self.rows:
            events = [e for e in self.events if (e["condition"], e["mission"]) ==
                      (r["condition"], r["mission"])]
            changed = [e for e in events if e["action"] != e["local_action"]]
            self.assertEqual(r["influenced_actions"], len(changed))
            self.assertEqual(r["positive_transfers"], sum(e["expected_delta"] > pilot.TRANSFER_THRESHOLD for e in changed))
            self.assertEqual(r["negative_transfers"], sum(e["expected_delta"] < -pilot.TRANSFER_THRESHOLD for e in changed))
            self.assertTrue(all(not e["exploratory"] and e["channel_open"] for e in changed))
            self.assertAlmostEqual(r["score"], sum(e["contribution"] for e in events), places=5)

    def test_matched_potential_outcomes_and_environment(self):
        observed = {}
        for e in self.events:
            key = (e["mission"], e["turn"], e["agent"], e["action"])
            outcome = (e["probability"], e["success"], e["reward"])
            if key in observed:
                self.assertEqual(outcome, observed[key])
            observed[key] = outcome
            env = pilot.environment_at(0, e["mission"], e["turn"] - 1, e["environment"])
            self.assertEqual(e["probability"], pilot.probability(e["agent"], e["action"], env))
        self.assertNotEqual(pilot.environment_at(0, 5, 0, "instable"),
                            pilot.environment_at(0, 5, 1, "instable"))

    def test_learning_changes_belief_not_physics(self):
        env = pilot.environment_at(0, 1, 0, "mixte")
        m = Memory(pilot.SKILLS["Explorateur"].copy())
        p = pilot.probability("Explorateur", "observation", env)
        for _ in range(25):
            m.learn("observation", 0.0)
        self.assertLess(m.values["observation"], 0.2)
        self.assertEqual(p, pilot.probability("Explorateur", "observation", env))
        self.assertEqual(pilot.SKILLS["Explorateur"]["observation"], 0.90)

    def test_reproducibility_including_logs_and_checkpoints(self):
        other = self.root / "repeat"
        self.assertEqual(self.rows, pilot.run_campaign(0, other))
        for path in self.out.rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (other / path.relative_to(self.out)).read_bytes())

    def test_observer_has_no_effect(self):
        other = self.root / "no_observer"
        self.assertEqual(self.rows, pilot.run_campaign(0, other, observe=False))
        self.assertFalse((other / "events.jsonl").exists())
        self.assertEqual((self.out / "missions.csv").read_bytes(),
                         (other / "missions.csv").read_bytes())
        self.assertEqual((self.out / "summary.csv").read_bytes(),
                         (other / "summary.csv").read_bytes())
        for checkpoint in (self.out / "checkpoints").rglob("*.json"):
            self.assertEqual(checkpoint.read_bytes(), (other / checkpoint.relative_to(self.out)).read_bytes())
        event = Event(**self.events[0])
        with self.assertRaises(FrozenInstanceError):
            event.action = "construction"

    def test_reject_cross_condition_checkpoint_and_overwrite(self):
        checkpoint = self.out / "checkpoints" / "isoles" / "mission-01.json"
        with self.assertRaises(ValueError):
            read_checkpoint(checkpoint, "memoire_partagee", 1, tuple(pilot.SKILLS))
        with self.assertRaises(FileExistsError):
            pilot.run_campaign(0, self.out)


if __name__ == "__main__":
    unittest.main()
