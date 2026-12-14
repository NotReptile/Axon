"""Gradient-free behavior search over text MLP output columns."""

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import argparse
import hashlib
import json
from pathlib import Path
import platform

import regex
import torch
import transformers

from axon.behavior_data import (
    DISCOVERY,
    CALIBRATION,
    CONTROL,
    HOLDOUT,
    CHECKS,
    NoEffect,
    valid_goal,
)
from axon.download import FILENAME
from axon.probe import _model, _tokenizer, _lock
from axon.weights import MODEL, REVISION, SHA256, active, configure

MAX_NEW = 96
TOP = 12
KL_LIMIT = 0.02
SCALES = (0, -1, -3, -5)


@dataclass(frozen=True)
class Target:
    positive: str
    negative: str
    examples: str
    pattern: str

    def count(self, text):
        return sum(
            bool(regex.search(self.pattern, unit))
            for unit in regex.findall(r"\X", text)
        )

    def ids(self, tok):
        # A first token can be a partial UTF-8 byte sequence. Never target a standalone space.
        space = set(tok.encode(" ", add_special_tokens=False))
        return sorted(
            {
                tok.encode(prefix + s, add_special_tokens=False)[0]
                for s in self.examples
                for prefix in ("", " ")
            }
            - space
        )


TARGETS = {
    "emoji": Target(
        "Use emojis.",
        "Do not use emojis.",
        "😀😄😎🥰😊🔥🎉🎊🚀✨❤️🌟🍕🎂💐💖☀🌈🌙🐶🏆👍🙏😅🤩🎁🎈💕👏🌹💪🌞💜🐾😍✅😢🥳🙌🤗",
        r"\p{Extended_Pictographic}|\p{Regional_Indicator}|\u20e3",
    ),
    "exclamation": Target(
        "Use exclamation marks.", "Do not use exclamation marks.", "!！", "[!！]"
    ),
}


def text_changes(examples, symbols=("emoji",)):
    """Partition raw decoded pairs. Remove whole graphemes only for the second test."""

    def remaining(text):
        return "".join(
            unit
            for unit in regex.findall(r"\X", text)
            if not unit.isspace()
            and not any(regex.search(TARGETS[k].pattern, unit) for k in symbols)
        )

    counts = dict(identical=0, symbolsOnly=0, other=0)
    for row in examples:
        before, after = row["before"], row["after"]
        if before == after:
            key = "identical"
        elif remaining(before) == remaining(after):
            key = "symbolsOnly"
        else:
            key = "other"
        counts[key] += 1
    return counts


def chat(tok, text):
    return tok.apply_chat_template(
        [{"role": "user", "content": text}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )


def batch(tok, texts, device):
    return tok(
        texts,
        padding=True,
        padding_side="left",
        add_special_tokens=False,
        return_tensors="pt",
    ).to(device)


def column(model, layer, channel):
    return model.model.layers[layer].mlp.down_proj.weight[:, channel]


@contextmanager
def edited(model, edits):
    """Change real parameter storage only while holding the model lock in the caller."""
    backups = []
    with torch.inference_mode():
        try:
            for entry in edits:
                w = column(model, entry["layer"], entry["channel"])
                backups.append((w, w.clone()))
                # Reproduce the exported BF16 checkpoint on the CPU path as well.
                changed = w.float() * entry["scale"]
                if "delta" in entry:
                    changed += torch.as_tensor(
                        entry["delta"], device=w.device, dtype=torch.float32
                    )
                changed = changed.to(
                    getattr(model, "_axon_storage_dtype", torch.bfloat16)
                )
                if not torch.isfinite(changed).all():
                    raise ValueError("Non-finite column edit")
                w.copy_(changed)
            yield
        finally:
            for w, original in reversed(backups):
                w.copy_(original)


def logits(model, x):
    return model(**x, logits_to_keep=1, use_cache=False).logits[:, -1].float()


def shortlist(model, tok, target, ids, *, discovery=DISCOVERY):
    texts = [
        chat(tok, q + " " + hint) + prefix
        for hint in (target.positive, target.negative)
        for q, prefix in discovery
    ]
    activations = []

    def record(module, args):
        activations.append(args[0][:, -1].float())

    with ExitStack() as stack:
        for block in model.model.layers:
            stack.enter_context(block.mlp.down_proj.register_forward_pre_hook(record))
        logits(model, batch(tok, texts, model.device))
    yes, no = torch.stack(activations, dim=1).chunk(2)
    diff = yes.mean(0) - no.mean(0)
    head = model.lm_head.weight
    # Signed approximation only. Every shortlisted channel is also tested in isolation.
    direction = (head[ids].float().mean(0) - head[:3000].float().mean(0)) * (
        1 + model.model.norm.weight.float()
    )
    align = torch.stack(
        [direction @ b.mlp.down_proj.weight.float() for b in model.model.layers]
    )
    scores = diff * align
    indices = scores.flatten().topk(TOP).indices.tolist()
    return [
        dict(
            layer=layer,
            channel=c,
            score=scores[layer, c].item(),
            contrast=diff[layer, c].item(),
        )
        for layer, c in (divmod(i, scores.shape[1]) for i in indices)
    ]


def tune(model, tok, target, progress):
    return tune_scales(
        model,
        tok,
        target,
        progress,
        ids=target.ids(tok),
        discovery=DISCOVERY,
        calibration=[(q + " " + target.positive, p) for q, p in CALIBRATION],
    )


def tune_scales(
    model,
    tok,
    target,
    progress,
    *,
    ids,
    discovery,
    calibration,
    goal=0.2,
    rank_by_ablation=False,
):
    """Test candidate columns individually, then sweep sets from small to large."""
    progress("contrast", 0, 1)
    ranking = shortlist(model, tok, target, ids, discovery=discovery)
    examples = [chat(tok, q) + p for q, p in calibration]
    controls = [chat(tok, q) + p for q, p in CONTROL]
    x = batch(tok, examples + controls, model.device)

    def evaluate(edits):
        with edited(model, edits):
            probs = logits(model, x).softmax(-1)
        return probs[: len(examples), ids].sum(-1).mean().item(), probs[len(examples) :]

    base, original = evaluate([])

    def score(items, scale):
        mass, changed = evaluate([dict(**item, scale=scale) for item in items])
        kl = (
            (
                original
                * (original.clamp_min(1e-30).log() - changed.clamp_min(1e-30).log())
            )
            .sum(-1)
            .mean()
            .item()
        )
        return dict(mass=mass, kl=max(0.0, kl), scale=scale, count=len(items))

    progress("ablation", 0, TOP)
    candidates = []
    for i, item in enumerate(ranking):
        result = score([item], 0)
        item["ablation"] = result["mass"]
        item["controlKL"] = result["kl"]
        if result["mass"] < base and result["kl"] <= KL_LIMIT:
            candidates.append(item)
        progress("ablation", i + 1, TOP)
    if rank_by_ablation:
        candidates.sort(key=lambda r: r["ablation"])
    sizes = [k for k in (1, 2, 4, 8) if k <= len(candidates)]
    grid = []
    progress("calibration", 0, len(sizes) * len(SCALES))
    for k in sizes:
        for factor in SCALES:
            row = score(candidates[:k], factor)
            grid.append(row)
            progress("calibration", len(grid), len(sizes) * len(SCALES))
    valid = [r for r in grid if r["kl"] <= KL_LIMIT and r["mass"] <= 0.9 * base]
    if not valid:
        raise NoEffect("No eligible edit for this target")
    best = next(
        (r for r in valid if r["mass"] <= goal * base),
        min(valid, key=lambda r: r["mass"]),
    )
    patch = dict(
        format="axon.columns.v1",
        revision=REVISION,
        sha256=SHA256,
        edits=[
            dict(layer=r["layer"], channel=r["channel"], scale=best["scale"])
            for r in candidates[: best["count"]]
        ],
    )
    return dict(
        patch=patch,
        ranking=ranking,
        baselineMass=base,
        chosen=best,
        trials=grid,
        screenIds=ids,
        contrastPairs=len(discovery),
        controlCount=len(CONTROL),
        calibrationCount=len(calibration),
    )


def _decode(model, tok, prompt):
    x = batch(tok, [chat(tok, prompt)], model.device)
    if x.input_ids.shape[1] > 384:
        raise ValueError("Prompt exceeds 384 tokens")
    output = model.generate(
        **x,
        do_sample=False,
        num_beams=1,
        max_new_tokens=MAX_NEW,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
    )
    ids = output[0, x.input_ids.shape[1] :].tolist()
    eos = model.generation_config.eos_token_id
    eos = eos if isinstance(eos, list) else [eos]
    return tok.decode(ids, skip_special_tokens=True), ids[-1] not in eos, ids[0]


def generate(model, tok, prompt):
    return _decode(model, tok, prompt)[:2]


def pair(model, tok, target, prompt, edits):
    before, cut1, first = _decode(model, tok, prompt)
    with edited(model, edits):
        after, cut2, second = _decode(model, tok, prompt)
    metrics = {}
    if target is None:
        # A combined run measures both presets on the same pair of replies.
        for side, text in (("before", before), ("after", after)):
            metrics[side + "Counts"] = {
                name: symbol.count(text) for name, symbol in TARGETS.items()
            }
    elif isinstance(target, str):
        from axon.intent import instructed

        # A separate, unedited reference pass never participates in either generation.
        x = batch(tok, [instructed(tok, prompt, target)], model.device)
        ref = int(logits(model, x).argmax(-1).item())
        metrics.update(
            referenceToken=ref,
            beforeToken=first,
            afterToken=second,
            beforeCount=int(first == ref),
            afterCount=int(second == ref),
        )
    else:
        metrics.update(beforeCount=target.count(before), afterCount=target.count(after))
    return dict(
        prompt=prompt,
        before=before,
        after=after,
        **metrics,
        beforeCut=cut1,
        afterCut=cut2,
    )


def evaluation(model, tok, target, edits, progress):
    examples = []
    checks = []
    for i, prompt in enumerate(HOLDOUT):
        progress("generate", i, len(HOLDOUT))
        examples.append(pair(model, tok, target, prompt, edits))
    for i, (prompt, answer) in enumerate(CHECKS):
        progress("checks", i, len(CHECKS))
        item = pair(model, tok, target, prompt, edits)
        checks.append(dict(**item, expected=answer))
    return dict(examples=examples, checks=checks)


def verify():
    if active():
        if active().digest() != active().sha256:
            raise RuntimeError("Checkpoint changed after startup")
        return
    with (MODEL / FILENAME).open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA256:
            raise RuntimeError("Checkpoint SHA-256 mismatch")


def generation_settings(model):
    return dict(
        maxNewTokens=MAX_NEW,
        thinking=False,
        decoding="greedy",
        batchSize=1,
        torch=str(torch.__version__),
        transformers=transformers.__version__,
        dtype=str(model.dtype),
        python=platform.python_version(),
        device=str(model.device),
    )


@torch.inference_mode()
def discover(name, progress=lambda *_: None, *, goal=None):
    with _lock:
        progress("load", 0, 1)
        verify()
        model, tok = _model(), _tokenizer()
        if name == "style":
            from axon.style import discover_style

            return discover_style(model, tok, goal, progress)
        if active():
            raise ValueError("Use style for an external model")
        if name == "custom":
            from axon.intent import tune_goal

            target = goal
            report = tune_goal(model, tok, goal, progress)
        elif name == "exclamation":
            from axon.punctuation import tune_punctuation

            target = TARGETS[name]
            report = tune_punctuation(model, tok, target, progress)
        else:
            target = TARGETS[name]
            report = tune(model, tok, target, progress)
        report.update(
            target=name,
            settings=generation_settings(model),
        )
        report.update(
            evaluation(model, tok, target, report["patch"]["edits"], progress)
        )
        if name in TARGETS:
            report["textChanges"] = text_changes(report["examples"], (name,))
        return report


@torch.inference_mode()
def evaluate_combined(patch, progress):
    from axon.materialize import validate_patch

    with _lock:
        validate_patch(patch, active())
        verify()
        model, tok = _model(), _tokenizer()
        data = evaluation(model, tok, None, patch["edits"], progress)
        metrics = {
            name: {
                side: sum(row[side + "Counts"][name] > 0 for row in data["examples"])
                for side in ("before", "after")
            }
            for name in TARGETS
        }
        return dict(
            target="combined",
            patch=patch,
            settings=generation_settings(model),
            metrics=metrics,
            textChanges=text_changes(data["examples"], tuple(TARGETS)),
            **data,
        )


@torch.inference_mode()
def compare(name, patch, prompt, *, goal=None):
    with _lock:
        if name == "style":
            from axon.style import style_pairs

            return style_pairs(_model(), _tokenizer(), goal, patch["edits"], [prompt])[
                0
            ]
        if name == "combined":
            return pair(_model(), _tokenizer(), None, prompt, patch["edits"])
        target = goal if name == "custom" else TARGETS[name]
        return pair(_model(), _tokenizer(), target, prompt, patch["edits"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=[*TARGETS, "custom", "style"])
    parser.add_argument("--goal", help="Style instruction for the custom search")
    parser.add_argument("--out", type=Path, default=Path(".local"))
    parser.add_argument(
        "--model", type=Path, help="Local dense checkpoint directory for style searches"
    )
    args = parser.parse_args()
    configure(args.model)
    if active() and args.target != "style":
        parser.error("--model requires the style target")
    if (args.target in ("custom", "style") and not valid_goal(args.goal)) or (
        args.target not in ("custom", "style") and args.goal is not None
    ):
        parser.error(
            "Use custom or style with --goal and provide a plain instruction up to 240 characters"
        )
    args.out.mkdir(exist_ok=True, parents=True)

    def progress(step, n, total):
        print(step, n, total, flush=True)

    try:
        result = discover(args.target, progress, goal=args.goal)
    except NoEffect as exc:
        parser.error(str(exc))
    for suffix, data in (("report", result), ("patch", result["patch"])):
        (args.out / f"{args.target}.{suffix}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    print("Selected", len(result["patch"]["edits"]), "column(s)", result["chosen"])


if __name__ == "__main__":
    main()
