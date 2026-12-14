"""Apply a portable column patch to a separate copy of a dense checkpoint."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from itertools import groupby
from pathlib import Path
from typing import NamedTuple

import numpy as np

from axon.download import FILENAME
from axon.weights import MODEL, REVISION, SHA256, Weights

LAYERS, WIDTH, HIDDEN = 24, 3584, 1024
SIDECARS = (
    "config.json",
    "model.safetensors.index.json",
    "chat_template.jinja",
    "tokenizer.json",
    "tokenizer_config.json",
    "merges.txt",
    "vocab.json",
    "preprocessor_config.json",
    "video_preprocessor_config.json",
    "LICENSE",
    "README.md",
)


class Edit(NamedTuple):
    layer: int
    channel: int
    scale: float
    delta: np.ndarray | None


def _number(value):
    return type(value) in (int, float) and abs(value) <= float(np.finfo(np.float32).max)


def validate_patch(patch: dict, source: Weights | None = None) -> list[Edit]:
    """Validate all edits before preparing the output directory."""
    if not isinstance(patch, dict) or patch.get("format") != "axon.columns.v1":
        raise ValueError("Expected an axon.columns.v1 patch")
    revision, sha = (source.revision, source.sha256) if source else (REVISION, SHA256)
    layers, width, hidden = (
        (source.layers, source.width, source.hidden)
        if source
        else (LAYERS, WIDTH, HIDDEN)
    )
    if patch.get("revision") != revision or patch.get("sha256") != sha:
        raise ValueError("Patch requires a different checkpoint revision or hash")
    rows = patch.get("edits")
    if not isinstance(rows, list) or not 1 <= len(rows) <= layers * width:
        raise ValueError("Expected a nonempty list of channel edits")
    seen = set()
    edits = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Edit {i} must be an object")
        layer, channel, scale = (row.get(k) for k in ("layer", "channel", "scale"))
        if type(layer) is not int or not 0 <= layer < layers:
            raise ValueError(f"Invalid layer in edit {i}")
        if type(channel) is not int or not 0 <= channel < width:
            raise ValueError(f"Invalid channel in edit {i}")
        if (layer, channel) in seen:
            raise ValueError(f"Duplicate channel {channel} in layer {layer}")
        seen.add((layer, channel))
        if not _number(scale) or abs(scale) > 8:
            raise ValueError(f"Scale in edit {i} must be between -8 and 8")
        delta = None
        if "delta" in row:
            values = row["delta"]
            if (
                not isinstance(values, list)
                or len(values) != hidden
                or not all(map(_number, values))
            ):
                raise ValueError(
                    f"Delta in edit {i} must contain {hidden} finite FP32 numbers"
                )
            delta = np.asarray(values, dtype=np.float32)
        edits.append(Edit(layer, channel, float(scale), delta))
    return sorted(edits, key=lambda e: e.layer)


def _apply_column(column: np.ndarray, edit: Edit):
    # BF16 stores the high 16 bits of IEEE float32. Round ties to even once,
    # after the two FP32 operations, including for negative values.
    values = (column.astype("<u4") << 16).view("<f4")
    with np.errstate(over="ignore", invalid="ignore"):
        values *= np.float32(edit.scale)
        if edit.delta is not None:
            values += edit.delta
    if not np.isfinite(values).all():
        raise ValueError("Edit overflowed FP32")
    bits = values.view("<u4")
    rounded = (bits + 0x7FFF + ((bits >> 16) & 1)) >> 16
    if ((rounded & 0x7F80) == 0x7F80).any():
        raise ValueError("Edit overflowed BF16")
    column[:] = rounded


def _edit_copy(path: Path, edits: list[Edit], source=None):
    hidden, width, dtype, sha = (
        (source.hidden, source.width, source.dtype, source.sha256)
        if source
        else (HIDDEN, WIDTH, "BF16", SHA256)
    )
    storage = np.dtype({"BF16": "<u2", "F16": "<f2", "F32": "<f4"}[dtype])
    # Hash the actual copy before reading its header or editing any bytes.
    with path.open("r+b") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != sha:
            raise ValueError("Local checkpoint SHA-256 mismatch")
        fp.seek(0)
        size = int.from_bytes(fp.read(8), "little")
        header = json.loads(fp.read(size))
        for layer, group in groupby(edits, key=lambda e: e.layer):
            name = (
                source.tensor_name(layer)
                if source
                else f"model.language_model.layers.{layer}.mlp.down_proj.weight"
            )
            item = header[name]
            start, end = item["data_offsets"]
            if (item["dtype"], item["shape"], end - start) != (
                dtype,
                [hidden, width],
                storage.itemsize * hidden * width,
            ):
                raise ValueError(f"Unexpected tensor layout for {name}")
            # Keep at most one projection matrix in memory. All unselected
            # columns, other tensors, metadata and byte offsets stay intact.
            fp.seek(8 + size + start)
            matrix = np.fromfile(fp, dtype=storage, count=hidden * width).reshape(
                hidden, width
            )
            for edit in group:
                if dtype == "BF16":
                    _apply_column(matrix[:, edit.channel], edit)
                else:
                    with np.errstate(over="ignore", invalid="ignore"):
                        values = matrix[:, edit.channel].astype(
                            np.float32
                        ) * np.float32(edit.scale)
                        if edit.delta is not None:
                            values += edit.delta
                        values = values.astype(storage)
                    if not np.isfinite(values).all():
                        raise ValueError(f"Edit overflowed {dtype}")
                    matrix[:, edit.channel] = values
            fp.seek(8 + size + start)
            fp.write(matrix)


def materialize(patch: dict, output: Path, source: Weights | None = None) -> Path:
    """Create a new local checkpoint. Never open a source file for writing."""
    edits = validate_patch(patch, source)
    folder = source.path if source else MODEL
    shard = source.file.name if source else FILENAME
    output = Path(output).expanduser()
    if os.path.lexists(output):
        raise FileExistsError(f"Output already exists: {output}")
    output = output.resolve()
    if output.is_relative_to(folder.resolve()):
        raise ValueError("Choose an output outside the source checkpoint")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".axon-") as tmp:
        staged = Path(tmp) / "checkpoint"
        staged.mkdir()
        sidecars = SIDECARS
        if source:
            names = (
                *SIDECARS,
                "generation_config.json",
                "special_tokens_map.json",
                "added_tokens.json",
                "tokenizer.model",
                "vocab.txt",
            )
            sidecars = [name for name in names if (folder / name).is_file()]
        for name in sidecars:
            shutil.copyfile(folder / name, staged / name)
        shutil.copyfile(folder / shard, staged / shard)
        _edit_copy(staged / shard, edits, source)
        if os.path.lexists(output):
            raise FileExistsError(f"Output already exists: {output}")
        staged.rename(output)
    return output


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patch", type=Path)
    parser.add_argument("output", type=Path, help="New checkpoint directory")
    parser.add_argument("--model", type=Path, help="Local source checkpoint directory")
    args = parser.parse_args()
    try:
        patch = json.loads(args.patch.read_bytes(), object_pairs_hook=_unique_keys)
        path = materialize(
            patch, args.output, Weights(args.model) if args.model else None
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Applied {len(patch['edits'])} channel edits to {path}")


if __name__ == "__main__":
    main()
