import unittest

import numpy as np
from safetensors import safe_open

from axon.weights import MODEL, Weights


@unittest.skipUnless(MODEL.is_dir(), "requires local weights")
class WeightsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weights = Weights()

    def test_exact_columns(self):
        with safe_open(str(self.weights.file), framework="pt", device="cpu") as source:
            for layer, channel in [(0, 0), (8, 192), (23, 3583)]:
                tensor = source.get_tensor(
                    f"model.language_model.layers.{layer}.mlp.down_proj.weight"
                )
                expected = tensor[:, channel].float().numpy()
                np.testing.assert_array_equal(
                    self.weights.matrix(layer, channel), expected
                )
                self.assertFalse(self.weights.maps[layer].flags.writeable)

    def test_atlas(self):
        data = np.frombuffer(self.weights.atlas, dtype="<f4").reshape(24, 3584, 4)
        self.assertTrue(np.isfinite(data).all())
        self.assertTrue((data[:, :, 3] > 0).all())
        self.assertAlmostEqual(
            data[8, 192, 3], np.linalg.norm(self.weights.matrix(8, 192)), places=5
        )
        self.assertEqual(self.weights.params, 873438784)
