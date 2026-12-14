"""Set AXON_TEST_MODEL=1 to run the real local checkpoint tests."""

import json
import os
import unittest
from unittest.mock import patch

from axon import probe


class ProbeValidation(unittest.TestCase):
    def test_bad_arguments_are_rejected_before_loading_weights(self):
        cases = [
            ("", 0),
            ("   ", 0),
            ("x" * 4097, 0),
            ("ok", -1),
            ("ok", 24),
            ("ok", True),
            ("ok", 1, 3584),
            ("ok", 1, -1),
            ("ok", 1, False),
            ("ok", 1, 0, float("nan")),
            ("ok", 1, 0, 9),
            ("ok", 1, None, 2),
        ]
        with patch.object(probe, "_model") as load:
            for arguments in cases:
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    probe.probe(*arguments)
            load.assert_not_called()


@unittest.skipUnless(
    os.getenv("AXON_TEST_MODEL") == "1", "requires local Qwen3.5 weights"
)
class LocalQwenProbe(unittest.TestCase):
    text = "The capital of France is"

    def test_real_logits_and_channel_intervention(self):
        import torch

        model = probe._model()
        down = model.model.layers[23].mlp.down_proj
        original_weights = down.weight.detach().clone()
        observed = []

        def capture(_module, inputs, _output):
            observed.append(inputs[0].detach().cpu().clone())

        with down.register_forward_hook(capture):
            baseline = probe.probe(self.text, 23)
            self.assertEqual(baseline["inputTokens"], 5)
            self.assertEqual(len(baseline["values"]), 3584)
            self.assertEqual(len(baseline["tokens"]), 5)
            self.assertIn(" Paris", [token["text"] for token in baseline["tokens"]])
            self.assertEqual(baseline["device"], str(model.device))
            json.dumps(baseline, allow_nan=False)

            index = max(range(3584), key=lambda i: abs(baseline["values"][i]))
            silenced = probe.probe(self.text, 23, index, 0.0)
            self.assertEqual(silenced["values"][index], 0)
            self.assertNotEqual(baseline["tokens"], silenced["tokens"])

        expected = observed[0].clone()
        expected[..., index] = 0
        self.assertTrue(torch.equal(expected, observed[1]))
        self.assertEqual(observed[0][0, -1].float().tolist(), baseline["values"])
        self.assertEqual(baseline, probe.probe(self.text, 23))
        self.assertTrue(torch.equal(original_weights, down.weight))

    def test_timeout_removes_hooks(self):
        text = "The capital of Germany is"
        baseline = probe.probe(text, 0)
        with (
            patch.object(probe, "FORWARD_TIMEOUT", -1),
            self.assertRaises(TimeoutError),
        ):
            probe.probe(text, 0, 1, 0.0)
        self.assertEqual(baseline, probe.probe(text, 0))

    def test_long_text_is_not_silently_truncated(self):
        with self.assertRaisesRegex(ValueError, "tokens"):
            probe.probe(" hello" * 257, 12)
