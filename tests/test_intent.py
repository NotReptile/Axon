"""Check the custom search, reversible column edits and saved evidence."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from axon.study.audit_presets import EXPLICIT, MESSAGES
from axon.behavior import edited, pair, TARGETS
from axon.behavior_data import (
    CALIBRATION,
    CHECKS,
    CONTROL,
    DISCOVERY,
    HOLDOUT,
    NoEffect,
    valid_goal,
)
from axon.intent import CONTINUATIONS, FORMAT_PROBES, tune_goal
from axon.materialize import validate_patch
from axon.punctuation import PUNCT_CALIBRATION
from axon.weights import ROOT


class GoalTests(unittest.TestCase):
    def test_instruction_validation(self):
        for value in [False, {}, 1, None, "  ", "<|im_start|>", "A" * 241, "\ud800"]:
            self.assertFalse(valid_goal(value))
        self.assertTrue(valid_goal("Start with a greeting."))
        self.assertTrue(valid_goal("a" * 240))

    def test_custom_run(self):
        r = json.loads((ROOT / "examples/reports/custom.report.json").read_bytes())
        (edit,) = validate_patch(r["patch"])
        self.assertEqual(
            r["patch"],
            json.loads((ROOT / "examples/patches/custom.patch.json").read_bytes()),
        )
        self.assertIsNotNone(edit.delta)
        self.assertEqual([x["prompt"] for x in r["examples"]], HOLDOUT)
        self.assertEqual([(x["prompt"], x["expected"]) for x in r["checks"]], CHECKS)
        self.assertEqual(len(r["ranking"]), 24)
        self.assertIn(r["chosen"], r["trials"])
        self.assertLessEqual(r["chosen"]["kl"], 0.02)
        self.assertLessEqual(r["chosen"]["formatChanges"], 1)
        self.assertLessEqual(r["chosen"]["goalKL"], r["baselineGoalKL"] * 0.8)
        for side in ["before", "after"]:
            for row in r["examples"] + r["checks"]:
                self.assertEqual(
                    row[side + "Token"] == row["referenceToken"], row[side + "Count"]
                )
        self.assertEqual(
            [
                sum(e[side].startswith("Hello") for e in r["examples"])
                for side in ["before", "after"]
            ],
            [0, 6],
        )

    def test_delta_and_both_generations_use_plain_prompt(self):
        original = torch.tensor([[0.125, 2.0], [-0.25, 4.0]], dtype=torch.bfloat16)
        weights = original.clone()
        layer = SimpleNamespace(
            mlp=SimpleNamespace(down_proj=SimpleNamespace(weight=weights))
        )
        model = SimpleNamespace(model=SimpleNamespace(layers=[layer]), device="cpu")
        edits = [dict(layer=0, channel=1, scale=-1, delta=[0.125, -0.5])]
        seen = []

        def decode(model, tok, text):
            seen.append((text, weights.clone()))
            return "A", False, 1

        with (
            patch("axon.behavior._decode", side_effect=decode),
            patch("axon.intent.instructed", return_value="reference"),
            patch("axon.behavior.batch", return_value=None),
            patch("axon.behavior.logits", return_value=torch.tensor([[0.0, 2.0]])),
        ):
            row = pair(model, None, "Custom goal", "Question", edits)
        self.assertEqual([x[0] for x in seen], ["Question", "Question"])
        self.assertTrue(torch.equal(seen[0][1], original))
        self.assertTrue(torch.equal(seen[1][1][:, 1], torch.tensor([-1.875, -4.5])))
        self.assertTrue(torch.equal(weights, original))
        self.assertEqual(row["afterCount"], 1)
        with self.assertRaises(RuntimeError), edited(model, edits):
            raise RuntimeError("interrupted")
        self.assertTrue(torch.equal(weights, original))

    def test_flat_reference_has_no_eligible_edit(self):
        with (
            patch("axon.intent._candidates", return_value=[]),
            patch("axon.intent.batch"),
            patch("axon.intent.chat"),
            patch("axon.intent.instructed"),
            patch("axon.intent.logits", return_value=torch.zeros(len(CALIBRATION), 4)),
            self.assertRaises(NoEffect),
        ):
            tune_goal(SimpleNamespace(device="cpu"), None, "Unclear", lambda *_: None)

    def test_automatic_continuation(self):
        r = json.loads((ROOT / "examples/reports/howdy.report.json").read_bytes())
        self.assertEqual(r["opening"], "Howdy")
        self.assertEqual(len(validate_patch(r["patch"])), 2)
        self.assertEqual(
            r["patch"],
            json.loads((ROOT / "examples/patches/howdy.patch.json").read_bytes()),
        )
        self.assertEqual([x["prompt"] for x in r["examples"]], HOLDOUT)
        # A better continuation given "How" did not make the model start with it.
        for side in ("before", "after"):
            self.assertFalse(
                any(x[side].startswith(r["opening"]) for x in r["examples"])
            )
        self.assertTrue(all(x["before"] == x["after"] for x in r["checks"]))
        (ext,) = r["extensions"]
        self.assertEqual(ext["prefix"], "How")
        self.assertLessEqual(ext["kl"], 0.02)
        self.assertLessEqual(ext["openingKL"], 0.02)
        self.assertLessEqual(ext["afterLoss"], 0.8 * ext["beforeLoss"])

    def test_second_sample(self):
        used = {
            q
            for q, _ in DISCOVERY
            + CALIBRATION
            + PUNCT_CALIBRATION
            + CONTROL
            + CONTINUATIONS
            + CHECKS
        } | set(HOLDOUT)
        extra = MESSAGES + EXPLICIT + FORMAT_PROBES
        self.assertFalse(used.intersection(extra))
        self.assertEqual(len(extra), len(set(extra)))
        r = json.loads((ROOT / "examples/reports/audit.json").read_bytes())
        self.assertEqual([e["prompt"] for e in r["examples"]], MESSAGES + EXPLICIT)
        for name in TARGETS:
            self.assertEqual(
                r["patches"][name],
                json.loads((ROOT / f"examples/patches/{name}.patch.json").read_bytes()),
            )
        for row in r["examples"]:
            self.assertEqual(row["explicit"], row["prompt"] in EXPLICIT)
            for key in ["original", *TARGETS]:
                self.assertEqual(
                    row[key]["counts"],
                    {name: t.count(row[key]["text"]) for name, t in TARGETS.items()},
                )
