"""One deterministic, layer-matched negative control for a saved report."""

import argparse
import json
from pathlib import Path
import random

import torch

from axon.behavior import TARGETS, edited, generate, verify
from axon.probe import _model, _tokenizer


@torch.inference_mode()
def measure(report, seed):
    verify()
    model, tok = _model(), _tokenizer()
    rng = random.Random(seed)
    edits = []
    used = {(e["layer"], e["channel"]) for e in report["patch"]["edits"]}
    for e in report["patch"]["edits"]:
        layer = e["layer"]
        width = model.model.layers[layer].mlp.down_proj.in_features
        channel = rng.choice([n for n in range(width) if (layer, n) not in used])
        used.add((layer, channel))
        edits.append(dict(layer=layer, channel=channel, scale=e["scale"]))
    rows = []
    with edited(model, edits):
        for row in report["examples"]:
            answer, cut = generate(model, tok, row["prompt"])
            rows.append(
                dict(
                    prompt=row["prompt"],
                    output=answer,
                    cut=cut,
                    count=TARGETS[report["target"]].count(answer),
                )
            )
            print(len(rows), flush=True)
    return dict(seed=seed, edits=edits, examples=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = measure(json.loads(args.report.read_bytes()), 42)
    args.destination.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(sum(bool(r["count"]) for r in result["examples"]))
