"""Combine compatible column patches for one checkpoint, optionally testing the result."""

import argparse
import hashlib
import json
from pathlib import Path

from axon.materialize import _unique_keys, validate_patch
from axon.weights import active, configure


class Conflict(ValueError):
    def __init__(self, conflicts):
        self.conflicts = conflicts
        self.layer = conflicts[0]["layer"]
        self.channel = conflicts[0]["channel"]
        super().__init__(
            f"Different edits target layer {self.layer}, channel {self.channel}"
        )


def read_patch(path):
    return json.loads(path.read_bytes(), object_pairs_hook=_unique_keys)


def patch_id(patch):
    encoded = json.dumps(patch, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def combine(patches, source=None):
    """Union edits against the same base. Never multiply a repeated scale twice."""
    if len(patches) < 2:
        raise ValueError("Select at least two patches")
    columns = {}
    parts = set()
    variants = {}
    for patch in patches:
        validate_patch(patch, source)
        owner = patch_id(patch)
        if owner in parts:
            continue
        parts.add(owner)
        for row in patch["edits"]:
            key = row["layer"], row["channel"]
            edit = {
                k: row[k] for k in ("layer", "channel", "scale", "delta") if k in row
            }
            columns.setdefault(key, edit)
            # Patches with the same edit can stay selected together.
            signature = (edit["scale"], tuple(edit.get("delta", ())))
            variants.setdefault(key, {}).setdefault(signature, []).append(owner)
    conflicts = [
        dict(layer=layer, channel=channel, groups=list(edits.values()))
        for (layer, channel), edits in sorted(variants.items())
        if len(edits) > 1
    ]
    if conflicts:
        raise Conflict(conflicts)
    first = patches[0]
    result = dict(
        format=first["format"],
        revision=first["revision"],
        sha256=first["sha256"],
        edits=[columns[key] for key in sorted(columns)],
        components=sorted(parts),
    )
    validate_patch(result, source)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patches", type=Path, nargs="+")
    parser.add_argument(
        "--out", type=Path, required=True, help="New combined JSON patch"
    )
    parser.add_argument("--model", type=Path, help="Source checkpoint for local models")
    parser.add_argument(
        "--report", type=Path, help="Also run the 20 prompts and six controls"
    )
    args = parser.parse_args()
    try:
        configure(args.model)
        patch = combine([read_patch(p) for p in args.patches], active())
        if args.report and (
            args.report.exists() or args.report.resolve() == args.out.resolve()
        ):
            parser.error("Use a new report path distinct from the patch")

        def save(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
                f.write("\n")

        save(args.out, patch)
        print(f"Saved {len(patch['edits'])} channels to {args.out}")
        if args.report:
            from axon.behavior import evaluate_combined

            result = evaluate_combined(
                patch, lambda step, i, n: print(step, i + 1, n, flush=True)
            )
            save(args.report, result)
            print(result["metrics"])
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
