"""Check a freshly loaded, standalone model against a paired Axon report."""

import argparse
import json
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from axon.behavior import generate, MAX_NEW
from axon.style import generate_batch, BATCH_SIZE, LIMIT


@torch.inference_mode()
def replay(model_dir, report, side):
    style = report.get("target") == "style"
    if report["settings"]["maxNewTokens"] != (LIMIT if style else MAX_NEW):
        raise ValueError("Incompatible generation limit")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = (
        torch.bfloat16
        if device == "cuda" and torch.cuda.is_bf16_supported()
        else torch.float32
    )
    if (style or report.get("target") == "combined") and device == "cuda":
        dtype = {
            "torch.float16": torch.float16,
            "torch.float32": torch.float32,
            "torch.bfloat16": torch.bfloat16,
        }[report["settings"]["dtype"]]
    tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    model = (
        AutoModelForCausalLM.from_pretrained(
            model_dir, dtype=dtype, local_files_only=True, use_safetensors=True
        )
        .eval()
        .to(device)
    )
    rows = report["examples"] + report["checks"]
    misses = []
    outputs = []
    if style:
        if report["settings"]["batchSize"] != BATCH_SIZE:
            raise ValueError("Incompatible batch size")
        for group in (report["examples"], report["checks"]):
            for start in range(0, len(group), BATCH_SIZE):
                prompts = [e["prompt"] for e in group[start : start + BATCH_SIZE]]
                outputs.extend(
                    (a, cut) for a, cut, _, _ in generate_batch(model, tok, prompts)
                )
    else:
        outputs = [generate(model, tok, row["prompt"]) for row in rows]
    for i, (row, (output, cut)) in enumerate(zip(rows, outputs, strict=True), 1):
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
