import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest

from release import analyse, blocking, gaps, Span

HERE = Path(__file__).parent


def fixture():
    return json.loads((HERE / "synthetic-qualifying.json").read_text())


class QualifyingTests(unittest.TestCase):
    def test_gap_accounts_for_all_checkpoints_and_asymmetric_headway(self):
        report = analyse(fixture())
        self.assertEqual(report["evaluated_ms"], [0, 4500])
        self.assertEqual(report["windows"], [dict(release_ms=[2450, 3500], meets_minimum=True)])
        self.assertEqual(report["earliest_release_ms"], 2450)
        self.assertEqual({b["checkpoint"] for b in report["blockers"]},
                         {"out_lap_exit", "push_start", "push_sector_one"})

    def test_minimum_window_and_late_traffic_can_prevent_recommendation(self):
        config = fixture()
        config["minimum_window_ms"] = 1051
        self.assertEqual(analyse(config)["windows"],
                         [dict(release_ms=[2450, 3500], meets_minimum=False)])
        self.assertIsNone(analyse(config)["earliest_release_ms"])
        config["cars"]["B"]["push_sector_one"][0][1] = 29700
        self.assertEqual(analyse(config)["windows"], [])

    def test_unknown_checkpoint_and_missing_horizon_do_not_inherit_clearance(self):
        config = fixture()
        config["cars"]["B"].pop("push_start")
        with self.assertRaisesRegex(ValueError, "each checkpoint"):
            analyse(config)
        config = fixture()
        config["search_ms"] = [4501, 7000]
        self.assertIsNone(analyse(config)["evaluated_ms"])
        self.assertIsNone(analyse(config)["earliest_release_ms"])

    def test_disjoint_ordered_passages_and_monotonic_own_clock(self):
        config = fixture()
        config["cars"]["A"]["push_start"].append([26800, 27100])
        with self.assertRaisesRegex(ValueError, "disjoint"):
            analyse(config)
        config = fixture()
        config["checkpoints"]["push_start"] = [9000, 20000]
        with self.assertRaisesRegex(ValueError, "must advance"):
            analyse(config)

    def test_brute_force_oracle_matches_window_sweep(self):
        rng = Random(47)
        window = Span(0, 50)
        for _ in range(300):
            cases = []
            holds = []
            for _ in range(8):
                a, b, width, rival_width, ahead, behind = (rng.randrange(20) for _ in range(6))
                own, rival = Span(a, a + width), Span(b, b + rival_width)
                cases.append((own, rival, ahead, behind))
                hold = blocking(own, rival, ahead, behind)
                clipped = Span(max(hold.first, window.first), min(hold.last, window.last))
                if clipped.first <= clipped.last:
                    holds.append(clipped)
            expected = [t for t in range(51)
                        if all(t + own.last + ahead <= rival.first
                               or t + own.first >= rival.last + behind
                               for own, rival, ahead, behind in cases)]
            self.assertEqual([t for w in gaps(window, holds) for t in range(w.first, w.last + 1)],
                             expected)

    def test_cli_outputs_a_reproducible_window(self):
        run = subprocess.run([sys.executable, "release.py", "synthetic-qualifying.json"],
                             cwd=HERE, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout)["earliest_release_ms"], 2450)
