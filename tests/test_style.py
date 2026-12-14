"""Tests for whole-reply measurement and portable dense checkpoints."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from safetensors.torch import save_file, load_file

from axon.behavior import edited
from axon.behavior_data import CHECKS
from axon.intent import FORMAT_PROBES, CONTINUATIONS
from axon.materialize import materialize, validate_patch
from axon import style
from axon.style_data import DISCOVERY, CALIBRATION, EVALUATION, contexts
from axon.weights import ROOT, Weights


class StyleTests(unittest.TestCase):
    def test_samples_are_separate(self):
        names = (
            [q for q, _, _ in DISCOVERY + CALIBRATION]
            + EVALUATION
            + [q for q, _ in CHECKS + CONTINUATIONS]
            + FORMAT_PROBES
        )
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(
            contexts(DISCOVERY)[:3],
            [(DISCOVERY[0][0], p) for p in ("", *DISCOVERY[0][1:])],
        )

    def test_stop_and_limit(self):
        model = SimpleNamespace(
            generation_config=SimpleNamespace(eos_token_id=1), device="cpu"
        )
        tok = SimpleNamespace(
            all_special_tokens=["<|im_end|>"],
            eos_token_id=1,
            pad_token_id=0,
            convert_tokens_to_ids=lambda _: 2,
            decode=lambda x, **kw: str(x),
        )
        model.generate = lambda **kw: torch.tensor(
            [[5, 6, 2, 0], [5, 7, 8, 1], [5, 6, 6, 6]]
        )

        class Batch(dict):
            input_ids = torch.zeros(3, 1)

        with (
            patch("axon.style.batch", return_value=Batch()),
            patch("axon.style.chat", return_value="test"),
        ):
            results = style.generate_batch(model, tok, ["a", "b", "c"])
        self.assertEqual([r[2] for r in results], [[6], [7, 8], [6, 6, 6]])
        self.assertEqual([r[1] for r in results], [False, False, True])

    def test_arbitrary_goal_no_shortening(self):
        messages = []

        def generates(model, tok, prompts, goal=None):
            messages.append(goal)
            return [("reply", False, [1, 2], []) for _ in prompts]

        with (
            patch("axon.style.generate_batch", side_effect=generates),
            patch("axon.style._stopping_columns") as columns,
        ):
            chosen, _ = style._length_search(
                None, None, "Use nautical vocabulary.", lambda *_: None
            )
        columns.assert_not_called()
        self.assertIsNone(chosen)
        self.assertEqual(messages, [None, "Use nautical vocabulary."])

    def test_reports(self):
        for name in ("style", "casual"):
            r = json.loads(
                (ROOT / "examples" / "reports" / (name + ".report.json")).read_bytes()
            )
            self.assertEqual(
                r["patch"],
                json.loads(
                    (
                        ROOT / "examples" / "patches" / (name + ".patch.json")
                    ).read_bytes()
                ),
            )
            self.assertTrue(validate_patch(r["patch"]))
            self.assertEqual([p["prompt"] for p in r["examples"]], EVALUATION)
            self.assertEqual(
                [(p["prompt"], p["expected"]) for p in r["checks"]], CHECKS
            )
            self.assertEqual(r["settings"]["maxNewTokens"], style.LIMIT)
            for p in r["examples"]:
                for side in ("before", "after"):
                    self.assertGreater(p[side + "Count"], 0)
                    self.assertEqual(p[side + "Cut"], p[side + "Count"] == style.LIMIT)
                    self.assertIsInstance(p[side + "Affinity"], float)
            if name == "style":
                self.assertEqual(r["mode"], "length")
                self.assertLess(
                    sum(e["afterCount"] for e in r["examples"]),
                    sum(e["beforeCount"] for e in r["examples"]),
                )
            else:
                self.assertEqual(r["mode"], "distribution")
                self.assertLess(
                    sum(r["chosen"]["parts"][1:]), sum(r["baselineParts"][1:])
                )


class LocalModels(unittest.TestCase):
    def test_dimensions_storage_precision_and_reversible_export(self):
        for dtype in (torch.float32, torch.float16, torch.bfloat16):
            with self.subTest(dtype=dtype), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "dense"
                path.mkdir()
                cfg = {"num_hidden_layers": 1, "intermediate_size": 4, "hidden_size": 7}
                (path / "config.json").write_text(json.dumps(cfg))
                (path / "generation_config.json").write_text("{}")
                name = "model.layers.0.mlp.down_proj.weight"
                original = (torch.arange(28).reshape(7, 4).float() / 11).to(dtype)
                save_file({name: original}, str(path / "model.safetensors"))
                source = Weights(path)
                self.assertEqual(len(source.atlas), 4 * 4 * 4)
                self.assertEqual(source.info()["width"], 4)
                self.assertTrue(
                    torch.equal(torch.from_numpy(source.matrix(0)), original.float())
                )
                data = dict(
                    format="axon.columns.v1",
                    revision=source.revision,
                    sha256=source.sha256,
                    edits=[dict(layer=0, channel=2, scale=-1.125, delta=[0.125] * 7)],
                )
                with self.assertRaises(ValueError):
                    validate_patch(dict(data, sha256="wrong"), source)
                with self.assertRaises(ValueError):
                    validate_patch(
                        dict(data, edits=[dict(data["edits"][0], channel=4)]), source
                    )
                out = materialize(data, Path(tmp) / "copy", source)
                runtime = original.float().clone()
                layer = SimpleNamespace(
                    mlp=SimpleNamespace(down_proj=SimpleNamespace(weight=runtime))
                )
                m = SimpleNamespace(
                    model=SimpleNamespace(layers=[layer]), _axon_storage_dtype=dtype
                )
                with edited(m, data["edits"]):
                    self.assertTrue(
                        torch.equal(
                            runtime,
                            load_file(str(out / "model.safetensors"))[name].float(),
                        )
                    )
                self.assertTrue(torch.equal(runtime, original.float()))
                self.assertTrue((out / "generation_config.json").exists())
                self.assertEqual(source.digest(), source.sha256)
                source.maps.clear()

    def test_quantization_rejected_before_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "config.json").write_text('{"quantization_config":{"bits":4}}')
            with self.assertRaisesRegex(ValueError, "Packed"):
                Weights(path)
