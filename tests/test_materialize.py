"""Use tiny synthetic BF16 tensors. No Qwen download or GPU is required."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch
from safetensors.torch import load_file, save_file

from axon import materialize as mat


def manifest(*edits):
    return {
        "format": "axon.columns.v1",
        "revision": mat.REVISION,
        "sha256": mat.SHA256,
        "edits": list(edits),
        "description": "extra metadata",
    }


class PatchValidationTest(unittest.TestCase):
    def test_metadata_and_shape(self):
        edit = dict(layer=23, channel=3583, scale=-8, delta=[0] * 1024)
        self.assertEqual(mat.validate_patch(manifest(edit))[0].delta.dtype, np.float32)
        for value in (
            None,
            {},
            [],
            manifest(),
            manifest(edit, edit),
            dict(manifest(edit), revision="stale"),
            dict(manifest(edit), sha256="stale"),
            dict(manifest(edit), format="axon.columns.v2"),
        ):
            with self.assertRaises(ValueError):
                mat.validate_patch(value)
        for key, wrong in {
            "layer": [24, -1, 0.1, True],
            "channel": [-1, 3584, 1.0, False],
            "scale": [9, -9, float("nan"), float("inf"), True, "2", None],
            "delta": [None, [], [0] * 1023, [0] * 1025, [False] * 1024, [1e99] * 1024],
        }.items():
            for value in wrong:
                with self.subTest(key=key), self.assertRaises(ValueError):
                    mat.validate_patch(manifest({**edit, key: value}))
        with self.assertRaises(ValueError):
            json.loads('{"layer":1,"layer":2}', object_pairs_hook=mat._unique_keys)

    def test_fp32_rounded_once_with_even_ties(self):
        column = np.array([0x3F80, 0x3F81, 0xBF80, 0xBF81], dtype="<u2")
        delta = np.array([1, 1, -1, -1], dtype=np.float32) / 256
        mat._apply_column(column, mat.Edit(0, 0, 1, delta))
        self.assertEqual(column.tolist(), [0x3F80, 0x3F82, 0xBF80, 0xBF82])
        with self.assertRaisesRegex(ValueError, "overflowed BF16"):
            mat._apply_column(
                column, mat.Edit(0, 0, 0, np.full(4, np.finfo(np.float32).max))
            )


class CheckpointCopyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "base"
        self.base.mkdir()
        self.out = self.base.parent / "result"
        (self.base / "config.json").write_text("{}")
        self.names = [
            f"model.language_model.layers.{i}.mlp.down_proj.weight" for i in range(2)
        ]
        self.weights = {
            name: (torch.arange(15).reshape(5, 3) + i).bfloat16()
            for i, name in enumerate(self.names)
        }
        self.weights["sentinel"] = torch.tensor([2.5])
        self.shard = self.base / mat.FILENAME
        save_file(self.weights, str(self.shard))
        self.raw = self.shard.read_bytes()
        self.enterContext(
            patch.multiple(
                mat,
                MODEL=self.base,
                LAYERS=2,
                WIDTH=3,
                HIDDEN=5,
                SIDECARS=("config.json",),
                SHA256=hashlib.sha256(self.raw).hexdigest(),
            )
        )
        self.patch = manifest(
            dict(layer=1, channel=2, scale=0),
            dict(layer=0, channel=0, scale=1.01, delta=[0.013] * 5),
            dict(layer=1, channel=1, scale=-1),
        )

    def test_new_copy_only_with_runtime_equivalent_columns(self):
        mat.materialize(self.patch, self.out)
        expected = self.weights
        expected[self.names[1]][:, 2] = 0
        expected[self.names[0]][:, 0] = (
            expected[self.names[0]][:, 0].float() * 1.01 + 0.013
        )
        expected[self.names[1]][:, 1] *= -1
        actual = load_file(str(self.out / mat.FILENAME))
        self.assertEqual(actual.keys(), expected.keys())
        for name, value in expected.items():
            self.assertTrue(torch.equal(actual[name], value))
        self.assertEqual((self.out / "config.json").read_text(), "{}")
        self.assertEqual(self.shard.read_bytes(), self.raw)

    def test_existing_or_nested_directory_refused(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            mat.materialize(self.patch, self.out)
        with self.assertRaises(ValueError):
            mat.materialize(self.patch, self.base / "nested" / "new")
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertFalse((self.base / "nested").exists())

    def test_bad_checkpoint_is_not_published(self):
        self.shard.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            mat.materialize(self.patch, self.out)
        self.assertEqual(list(self.base.parent.iterdir()), [self.base])
