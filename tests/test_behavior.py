import json
from types import SimpleNamespace
import unittest

import torch

from axon.behavior import TARGETS, edited
from axon.behavior_data import CALIBRATION, CHECKS, CONTROL, DISCOVERY, HOLDOUT
from axon.materialize import validate_patch
from axon.weights import ROOT


class BehaviorTests(unittest.TestCase):
    def test_clusters(self):
        measure = TARGETS["emoji"].count
        self.assertEqual(measure("🐶🧢✨"), 3)
        self.assertEqual(measure("👨‍👩‍👧‍👦👍🏾🇫🇷1️⃣❤️"), 5)
        self.assertEqual(measure("Hello! 123. Welcome :)"), 0)
        self.assertEqual(TARGETS["exclamation"].count("Wow! Great！"), 2)

    def test_column_restored_on_success_and_failure(self):
        weight = torch.randn(64, 4, dtype=torch.bfloat16)
        original = weight.clone()
        layer = SimpleNamespace(
            mlp=SimpleNamespace(down_proj=SimpleNamespace(weight=weight))
        )
        model = SimpleNamespace(model=SimpleNamespace(layers=[layer]))
        edits = [dict(layer=0, channel=2, scale=-5)]
        with edited(model, edits):
            self.assertTrue(torch.equal(weight[:, 2], original[:, 2] * -5))
            self.assertTrue(torch.equal(weight[:, :2], original[:, :2]))
        self.assertTrue(torch.equal(weight, original))
        with (
            self.assertRaises(IndexError),
            edited(model, edits + [dict(layer=99, channel=2, scale=0)]),
        ):
            self.fail("unexpectedly applied an invalid edit")
        self.assertTrue(torch.equal(weight, original))

    def test_disjoint_prompts(self):
        seen = [q for q, _ in DISCOVERY + CALIBRATION + CONTROL + CHECKS] + HOLDOUT
        self.assertEqual(len(seen), len(set(seen)))

    def test_bundled_results(self):
        for name, target in TARGETS.items():
            report = json.loads(
                (ROOT / "examples" / "reports" / f"{name}.report.json").read_bytes()
            )
            patch = json.loads(
                (ROOT / "examples" / "patches" / f"{name}.patch.json").read_bytes()
            )
            self.assertEqual(report["patch"], patch)
            self.assertEqual([x["prompt"] for x in report["examples"]], HOLDOUT)
            self.assertEqual(
                [(x["prompt"], x["expected"]) for x in report["checks"]], CHECKS
            )
            self.assertLessEqual(report["chosen"]["kl"], 0.02)
            for edit in validate_patch(patch):
                candidate = next(
                    r
                    for r in report["ranking"]
                    if (r["layer"], r["channel"]) == (edit.layer, edit.channel)
                )
                self.assertLess(candidate["ablation"], report["baselineMass"])
            for pair in report["examples"] + report["checks"]:
                for key in ["before", "after"]:
                    self.assertEqual(target.count(pair[key]), pair[key + "Count"])

    def test_random_control(self):
        control = json.loads(
            (ROOT / "examples/reports/emoji.control.json").read_bytes()
        )
        patch = json.loads((ROOT / "examples/patches/emoji.patch.json").read_bytes())
        for a, b in zip(control["edits"], patch["edits"], strict=True):
            self.assertEqual((a["layer"], a["scale"]), (b["layer"], b["scale"]))
            self.assertNotEqual(a["channel"], b["channel"])
        for prompt, row in zip(HOLDOUT, control["examples"], strict=True):
            self.assertEqual(prompt, row["prompt"])
            self.assertEqual(TARGETS["emoji"].count(row["output"]), row["count"])
