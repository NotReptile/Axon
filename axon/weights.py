"""Read-only, memory-mapped view of dense language MLP output projections."""

from functools import cached_property
from pathlib import Path
import hashlib
import json
import math
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "Qwen3.5-0.8B"
REVISION = "2fc06364715b967f1860aea9cf38778875588b17"
SHA256 = "04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696"


_local = None


def configure(path):
    """Select one local checkpoint at process startup, before loading a model."""
    global _local
    if path is not None and Path(path).resolve() != MODEL.resolve():
        if _local is not None:
            raise RuntimeError("Start a separate process to change checkpoints")
        _local = Weights(Path(path).resolve())
    return _local


def active():
    return _local


class Weights:
    def __init__(self, path=MODEL):
        self.path = Path(path).resolve()
        self.bundled = self.path == MODEL.resolve()
        config = json.loads((self.path / "config.json").read_bytes())
        cfg = config.get("text_config", config)
        if "quantization_config" in cfg or "quantization_config" in config:
            raise ValueError(
                "Packed checkpoints are not supported. Use dense Safetensors."
            )
        self.layers = cfg["num_hidden_layers"]
        self.width = cfg["intermediate_size"]
        self.hidden = cfg["hidden_size"]
        shards = list(self.path.glob("*.safetensors"))
        if len(shards) != 1:
            raise ValueError("Expected one dense Safetensors weight file")
        self.file = shards[0]
        from safetensors import safe_open

        with safe_open(str(self.file), framework="numpy", device="cpu") as source:
            names = set(source.keys())
        stems = ("model.language_model.layers", "model.layers")
        self.stem = next(
            (k for k in stems if f"{k}.0.mlp.down_proj.weight" in names), None
        )
        if not self.stem:
            raise ValueError("Missing supported dense MLP down_proj layout")
        with self.file.open("rb") as fp:
            header_size = int.from_bytes(fp.read(8), "little")
            header = json.loads(fp.read(header_size))
        self.params = sum(
            math.prod(v["shape"]) for k, v in header.items() if k != "__metadata__"
        )
        self.maps = []
        self.dtype = header[self.tensor_name(0)]["dtype"]
        types = {"BF16": "<u2", "F16": "<f2", "F32": "<f4"}
        if self.dtype not in types:
            raise ValueError("Expected BF16, F16 or F32 MLP weights")
        for layer in range(self.layers):
            item = header[self.tensor_name(layer)]
            if item["dtype"] != self.dtype or item["shape"] != [
                self.hidden,
                self.width,
            ]:
                raise ValueError(f"Unexpected down_proj format in layer {layer}")
            self.maps.append(
                np.memmap(
                    self.file,
                    mode="r",
                    dtype=types[self.dtype],
                    shape=tuple(item["shape"]),
                    offset=8 + header_size + item["data_offsets"][0],
                )
            )
        if not self.bundled:
            self._check_loader()
        self.sha256 = SHA256 if self.bundled else self.digest()
        self.revision = REVISION if self.bundled else "local-" + self.sha256[:16]

    def _check_loader(self):
        # The file inspected and the file Transformers loads must coincide.
        index = self.path / "model.safetensors.index.json"
        if index.is_file():
            mapping = json.loads(index.read_bytes())["weight_map"]
            if set(mapping.values()) != {self.file.name}:
                raise ValueError("Unsupported mapping or sharded model")
        elif self.file.name != "model.safetensors":
            raise ValueError("Expected model.safetensors or a single-file index")
        if (self.path / "adapter_config.json").exists():
            raise ValueError("Choose a full checkpoint, not an adapter")

    def tensor_name(self, i):
        return f"{self.stem}.{i}.mlp.down_proj.weight"

    def digest(self):
        with self.file.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    def matrix(self, layer, neuron=None):
        data = self.maps[layer]
        if neuron is not None:
            data = data[:, neuron]
        if self.dtype == "BF16":
            return (data.astype("<u4") << 16).view("<f4")
        return data.astype("<f4")

    def info(self):
        return dict(
            name=self.path.name,
            layers=self.layers,
            width=self.width,
            hidden=self.hidden,
            parameters=self.params,
            bytes=self.file.stat().st_size,
            revision=self.revision,
            dtype=self.dtype,
            bundled=self.bundled,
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
