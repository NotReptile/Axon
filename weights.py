"""Read-only, memory-mapped view of the Qwen language MLP output projections."""

from functools import cached_property
from pathlib import Path
import json
import math
import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "Qwen3.5-0.8B"
REVISION = "2fc06364715b967f1860aea9cf38778875588b17"
SHA256 = "04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696"


class Weights:
    def __init__(self, path=MODEL):
        cfg = json.loads((path / "config.json").read_bytes())["text_config"]
        self.layers = cfg["num_hidden_layers"]
        self.width = cfg["intermediate_size"]
        self.hidden = cfg["hidden_size"]
        (self.file,) = path.glob("*.safetensors")
        with self.file.open("rb") as fp:
            header_size = int.from_bytes(fp.read(8), "little")
            header = json.loads(fp.read(header_size))
        self.params = sum(
            math.prod(v["shape"]) for k, v in header.items() if k != "__metadata__"
        )
        self.maps = []
        for layer in range(self.layers):
            item = header[f"model.language_model.layers.{layer}.mlp.down_proj.weight"]
            if item["dtype"] != "BF16" or item["shape"] != [self.hidden, self.width]:
                raise ValueError(f"Unexpected down_proj format in layer {layer}")
            self.maps.append(
                np.memmap(
                    self.file,
                    mode="r",
                    dtype="<u2",
                    shape=tuple(item["shape"]),
                    offset=8 + header_size + item["data_offsets"][0],
                )
            )

    def matrix(self, layer, neuron=None):
        data = self.maps[layer]
        if neuron is not None:
            data = data[:, neuron]
        return (data.astype("<u4") << 16).view("<f4")

    def info(self):
        return dict(
            name="Qwen3.5-0.8B",
            layers=self.layers,
            width=self.width,
            hidden=self.hidden,
            parameters=self.params,
            bytes=self.file.stat().st_size,
            revision=REVISION,
        )

    @cached_property
    def atlas(self):
        # A fixed random projection of normalized columns gives each channel
        # a stable address. Compress outliers and warp sheets for readability.
        rng = np.random.default_rng(42)
        basis = rng.normal(size=(5, self.hidden)).astype(np.float32)
        atlas = np.empty((self.layers, self.width, 4), dtype="<f4")
        for layer in range(self.layers):
            weights = self.matrix(layer)
            norm = np.linalg.norm(weights, axis=0)
            raw = np.einsum("ab,bc->ac", basis, weights) / np.maximum(norm, 1e-10)
            raw = (raw - raw.mean(axis=1, keepdims=True)) / np.maximum(
                raw.std(axis=1, keepdims=True), 1e-6
            )
            a, b, c, d, e = np.tanh(raw * 0.56)
            # Interleaved groups create folded ribbons around the same volume.
            t = layer * 2.39996323
            u = (layer + 0.5) / self.layers
            x = 0.65 * np.cos(t) * (0.8 + 0.2 * np.sin(7 * u)) + 0.66 * a
            y = 0.66 * np.sin(t) * (0.7 + 0.28 * np.cos(9 * u)) + 0.52 * b
            z = 0.57 * np.sin(2 * t + 0.9) + 0.47 * c
            y += (
                0.18 * np.sin(5 * x + 2 * z + t * 0.16)
                + 0.055 * np.cos(12 * x - 6 * z)
                + 0.09 * d
            )
            x += (
                0.16 * np.sin(5 * y + 2 * z) + 0.072 * np.sin(11 * z + 5 * y) + 0.08 * e
            )
            z += 0.16 * np.sin(5 * x - 4 * y)
            atlas[layer, :, 0] = x * 1.12
            atlas[layer, :, 1] = y + 0.14 * x
            atlas[layer, :, 2] = z
            atlas[layer, :, 3] = norm
        return atlas.tobytes()
