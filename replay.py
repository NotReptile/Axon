"""Check a freshly loaded, standalone model against a paired Axon report."""

import argparse
import json
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from behavior import generate, MAX_NEW


@torch.inference_mode()
def replay(model_dir, report, side):
    if report["settings"]["maxNewTokens"] != MAX_NEW:
        raise ValueError("Incompatible generation limit")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = (
        torch.bfloat16
        if device == "cuda" and torch.cuda.is_bf16_supported()
        else torch.float32
    )
    tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = (
        AutoModelForCausalLM.from_pretrained(
            model_dir, dtype=dtype, local_files_only=True, use_safetensors=True
        )
        .eval()
        .to(device)
    )
    rows = report["examples"] + report["checks"]
    misses = []
    for i, row in enumerate(rows, 1):
        output, cut = generate(model, tok, row["prompt"])
        ok = (output, cut) == (row[side], row[side + "Cut"])
        if not ok:
            misses.append(i)
        print(f"{i}/{len(rows)}  {'match' if ok else 'different'}", flush=True)
    if misses:
        raise SystemExit(f"Different outputs at one-based row numbers {misses}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--side", choices=["before", "after"], default="after")
    args = parser.parse_args()
    replay(args.model, json.loads(args.report.read_bytes()), args.side)
