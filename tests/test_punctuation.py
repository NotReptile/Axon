"""Boundary prompts and gradient-free selection, without a model download."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from axon.behavior import TARGETS, tune_scales
from axon.behavior_data import CHECKS, CONTROL, HOLDOUT
from axon.punctuation import PUNCT_CALIBRATION, PUNCT_DISCOVERY, _mark_ids


class PunctuationTests(unittest.TestCase):
    def test_prompts_stop_before_punctuation_and_are_disjoint(self):
        pairs = PUNCT_DISCOVERY + PUNCT_CALIBRATION
        target = TARGETS["exclamation"]
        for _, prefix in pairs:
            self.assertTrue(prefix)
            self.assertFalse(target.count(prefix))
        keys = [q for q, _ in pairs + CONTROL + CHECKS] + HOLDOUT
        self.assertEqual(len(keys), len(set(keys)))

    def test_only_tokens_with_marks_are_counted(self):
        class Tokenizer:
            def encode(self, text, *, add_special_tokens):
                return list(text.replace("!!", "X"))

            def decode(self, tokens):
                return "".join(tokens).replace("X", "!!")

        ids = _mark_ids(Tokenizer(), TARGETS["exclamation"])
        self.assertEqual(set(ids), {"!", "！", "X"})

    def test_selection_prioritizes_measured_effect_and_rejects_control_drift(self):
        # Column 0 is weak. Column 1 changes both prompts. Only column 2
        # suppresses the target token strongly without disturbing controls.
        weight = torch.ones(1, 3)
        layer = SimpleNamespace(
            mlp=SimpleNamespace(down_proj=SimpleNamespace(weight=weight))
        )
        model = SimpleNamespace(model=SimpleNamespace(layers=[layer]), device="cpu")
        ranking = [dict(layer=0, channel=i) for i in range(3)]

        def logits(_, inputs):
            a, b, c = weight[0] - 1
            return torch.tensor([[a + 9 * b + 3 * c, 0]] + [[b, 0]] * len(CONTROL))

        with (
            patch("axon.behavior.shortlist", return_value=ranking),
            patch("axon.behavior.chat", side_effect=lambda _, q: q),
            patch("axon.behavior.batch", return_value=None),
            patch("axon.behavior.logits", side_effect=logits),
        ):
            report = tune_scales(
                model,
                None,
                None,
                lambda *_: None,
                ids=[0],
                discovery=[],
                calibration=[("test", "hello")],
                goal=0.02,
                rank_by_ablation=True,
            )

        self.assertEqual(report["patch"]["edits"], [dict(layer=0, channel=2, scale=-1)])
        self.assertTrue(torch.equal(weight, torch.ones_like(weight)))


if __name__ == "__main__":
    unittest.main()
