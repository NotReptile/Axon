"""Forward-only search for MLP edits affecting whole replies."""

from contextlib import ExitStack
from functools import partial
import math

import torch

from axon.behavior import batch, chat, edited, logits
from axon.behavior_data import NoEffect, valid_goal
from axon.intent import FORMAT_PROBES, CONTINUATIONS, instructed, kl
from axon.style_data import DISCOVERY, CALIBRATION, EVALUATION, contexts
from axon.behavior_data import CHECKS
from axon.weights import active, REVISION, SHA256
import platform
import transformers

LIMIT = 224
BATCH_SIZE = 4


def _measure(model, tok, goal, items):
    """Read the same token positions with and without the instruction."""
    texts = [
        f(q) + p
        for f in (lambda q: instructed(tok, q, goal), lambda q: chat(tok, q))
        for q, p in items
    ]
    activations, states = {}, {}

    def record(idx, mod, args):
        activations[idx] = args[0][:, -1].float().clone()

    def hidden(idx, mod, args, out):
        states[idx] = out[:, -1].float().clone()

    with ExitStack() as stack:
        for i, b in enumerate(model.model.layers):
            stack.enter_context(
                b.mlp.down_proj.register_forward_pre_hook(partial(record, i))
            )
            stack.enter_context(b.register_forward_hook(partial(hidden, i)))
        logits(model, batch(tok, texts, model.device))
    return activations, states


def candidates(model, tok, goal):
    rows = contexts(DISCOVERY)
    # Chunk long instructions to bound temporary activation memory.
    parts = [
        _measure(model, tok, goal, rows[i : i + 12]) for i in range(0, len(rows), 12)
    ]
    for layer in range(len(model.model.layers)):

        def joined(key):
            chunks = [group[key][layer].chunk(2) for group in parts]
            return tuple(torch.cat(side) for side in zip(*chunks))

        guided, plain = joined(1)
        _, a = joined(0)
        # Compare residuals at the opening, mid-sentence and after a thought.
        # The mean activation of the chosen channels reproduces this shift.
        shift = (guided - plain).mean(0)
        mean = a.mean(0)
        noise = a.var(0) + 1e-4 * mean.square().max() + 1e-12
        strength = mean.abs() / noise.sqrt()
        indices = strength.topk(min(6, a.shape[1])).indices
        mu = mean[indices]
        coeff = mu / noise[indices]
        coeff = coeff / (mu @ coeff).clamp_min(1e-9)
        deltas = coeff[:, None] * shift[None, :]
        if not torch.isfinite(deltas).all():
            continue
        yield [
            dict(layer=layer, channel=j, scale=1, delta=d)
            for j, d in zip(indices.tolist(), deltas)
        ]


def tune_style(model, tok, goal, progress):
    if not valid_goal(goal):
        raise ValueError("Invalid instruction")
    progress("contrast", 0, 1)
    groups = list(candidates(model, tok, goal))
    samples = contexts(CALIBRATION)
    n = len(samples)
    x = batch(
        tok,
        [chat(tok, q) + p for q, p in samples + CONTINUATIONS]
        + [chat(tok, q) for q in FORMAT_PROBES],
        model.device,
    )
    teacher = logits(
        model,
        batch(tok, [instructed(tok, q, goal) + p for q, p in samples], model.device),
    ).log_softmax(-1)
    base = logits(model, x).log_softmax(-1)

    def losses(result):
        return [kl(teacher[i::3], result[i:n:3]) for i in range(3)]

    before = losses(base)
    baseline = sum(before) / 3
    if not math.isfinite(baseline) or baseline < 0.03:
        raise NoEffect("Insufficient contrast")

    def scaled(group, gain):
        return [dict(e, delta=gain * e["delta"]) for e in group]

    trials = []

    def test(group, gain):
        with edited(model, scaled(group, gain)):
            result = logits(model, x).log_softmax(-1)
        parts = losses(result)
        loss = sum(parts) / 3
        end = n + len(CONTINUATIONS)
        drift = kl(base[n:end], result[n:end])
        changed = (base[end:].argmax(-1) != result[end:].argmax(-1)).sum().item()
        cost = loss / baseline + drift + 0.08 * changed
        if not math.isfinite(cost):
            return math.inf
        trials.append(
            dict(
                layer=group[0]["layer"],
                gain=gain,
                cost=cost,
                kl=drift,
                formatChanges=changed,
                goalKL=loss,
                parts=parts,
            )
        )
        return cost

    ranking = []
    for i, group in enumerate(groups, 1):
        cost = test(group, 0.6)
        if math.isfinite(cost):
            ranking.append((cost, group))
        progress("ablation", i, len(groups))
    ranking.sort(key=lambda item: item[0])
    for i, (_, group) in enumerate(ranking[:6], 1):
        for gain in (0.25, 0.4, 0.8, 1.0, 1.25):
            test(group, gain)
        progress("calibration", i, min(len(ranking), 6))
    valid = [
        r
        for r in trials
        if r["formatChanges"] <= 1
        and r["kl"] <= 0.12
        and r["goalKL"] <= baseline * 0.9
        and sum(r["parts"][1:]) < sum(before[1:]) * 0.98
    ]
    if not valid:
        raise NoEffect("No eligible full-response edit")
    best = min(valid, key=lambda r: r["cost"])
    selected = next(group for _, group in ranking if group[0]["layer"] == best["layer"])
    edits = scaled(selected, best["gain"])
    return dict(
        goal=goal,
        baselineGoalKL=baseline,
        baselineParts=before,
        chosen=best,
        trials=trials,
        contrastPairs=len(DISCOVERY),
        calibrationCount=n,
        controlCount=len(CONTINUATIONS),
        formatCount=len(FORMAT_PROBES),
        ranking=[dict(layer=g[0]["layer"], cost=cost) for cost, g in ranking],
        edits=[dict(e, delta=e["delta"].tolist()) for e in edits],
    )


def stops(model, tok):
    stop = model.generation_config.eos_token_id
    ids = stop if isinstance(stop, list) else [stop]
    ids = [*ids, tok.eos_token_id]
    # Some chat checkpoints use a different end-of-turn token.
    if "<|im_end|>" in tok.all_special_tokens:
        ids.append(tok.convert_tokens_to_ids("<|im_end|>"))
    result = list(dict.fromkeys(i for i in ids if i is not None))
    if not result:
        raise ValueError("Missing end token")
    return result


def generate_batch(model, tok, questions, goal=None):
    text = [instructed(tok, q, goal) if goal else chat(tok, q) for q in questions]
    x = batch(tok, text, model.device)
    if x.input_ids.shape[1] > 384 and not goal:
        raise ValueError("Prompt exceeds 384 tokens")
    end = stops(model, tok)
    y = model.generate(
        **x,
        do_sample=False,
        num_beams=1,
        max_new_tokens=LIMIT,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
        eos_token_id=end,
    )[:, x.input_ids.shape[1] :]
    rows = []
    for ids in y.tolist():
        length = next((i for i, k in enumerate(ids) if k in end), len(ids))
        rows.append(
            (
                tok.decode(ids[:length], skip_special_tokens=True),
                length == len(ids),
                ids[:length],
                ids[length : length + 1],
            )
        )
    return rows


def _stopping_columns(model, tok):
    """Choose last-layer channels that fire at complete sentences."""
    rows = contexts(DISCOVERY)
    # List introductions, heading breaks and unfinished clauses need continuations.
    incomplete = [
        "Example:",
        "Here are some options:",
        "For example:\n\n",
        "Here is how it works:\n\n",
        "Here are some ideas:",
        "### 1. **Start**",
        "For starters,",
        "One option is",
    ]
    rows += [
        (q, incomplete[i % len(incomplete)]) for i, (q, _, _) in enumerate(DISCOVERY)
    ]
    block = model.model.layers[-1]
    acts = []

    def record(module, args):
        acts.append(args[0][:, -1].float())

    with block.mlp.down_proj.register_forward_pre_hook(record):
        inputs = batch(tok, [chat(tok, q) + p for q, p in rows], model.device)
        states = []

        def capture(mod, args, out):
            states.append(out[:, -1].float())

        with block.register_forward_hook(capture):
            logits(model, inputs)
    a = acts[0][: 3 * len(DISCOVERY)].reshape(len(DISCOVERY), 3, -1)
    avoid = acts[0][3 * len(DISCOVERY) :]
    v = a[:, 2]
    mean = v.mean(0)
    noise = (
        a[:, :2].square().mean((0, 1))
        + avoid.square().mean(0)
        + v.var(0) * 0.1
        + mean.square().max() * 0.0001
        + 1e-12
    )
    indices = (mean.abs() / noise.sqrt()).topk(min(4, len(mean))).indices
    coef = mean[indices] / noise[indices]
    coef = coef / (coef @ mean[indices]).clamp_min(1e-9)
    # Use the effective norm scale of the actual decoder by measuring the
    # local response to an output direction. Qwen3.5 stores scale minus one.
    norm = model.model.norm
    scale = norm.weight.float()
    if "Qwen3_5" in type(norm).__name__:
        scale = scale + 1
    head = model.lm_head.weight
    token = (
        tok.convert_tokens_to_ids("<|im_end|>")
        if "<|im_end|>" in tok.all_special_tokens
        else stops(model, tok)[0]
    )
    axis = (head[token].float() - head[:3000].float().mean(0)) * scale
    rms = states[0][2 : 3 * len(DISCOVERY) : 3].square().mean(-1).sqrt().mean()
    direction = axis * rms / axis.square().sum().clamp_min(1e-12)
    return [
        dict(layer=len(model.model.layers) - 1, channel=j, scale=1, delta=c * direction)
        for j, c in zip(indices.tolist(), coef)
    ]


def _length_search(model, tok, goal, progress):
    questions = [q for q, _, _ in CALIBRATION]

    def lengths(instruction=None):
        return [
            len(row[2]) for row in generate_batch(model, tok, questions, instruction)
        ]

    progress("reference", 0, 2)
    plain = lengths()
    progress("reference", 1, 2)
    guided = lengths(goal)
    info = dict(plain=plain, guided=guided, tests=[])
    if (
        not sum(plain)
        or sum(guided) > 0.8 * sum(plain)
        or sum(y < x for x, y in zip(plain, guided)) < 4
    ):
        return None, info
    group = _stopping_columns(model, tok)
    # Protect a range of partial sentences and format-constrained questions.
    probes = [chat(tok, q) + p for q, p in CONTINUATIONS] + [
        chat(tok, q) for q in FORMAT_PROBES
    ]
    x = batch(tok, probes, model.device)
    base = logits(model, x).log_softmax(-1)
    valid = []
    gains = (8, 9, 10, 12, 14)
    for i, gain in enumerate(gains, 1):
        progress("calibration", i, len(gains))
        edits = [dict(e, delta=gain * e["delta"]) for e in group]
        with edited(model, edits):
            prediction = logits(model, x).log_softmax(-1)
            n = len(CONTINUATIONS)
            changed = int((base[n:].argmax(-1) != prediction[n:].argmax(-1)).sum())
            drift = kl(base[:n], prediction[:n])
            if not math.isfinite(drift) or drift > 0.12 or changed:
                continue
            generated = generate_batch(model, tok, questions)
            lengths_after = [len(row[2]) for row in generated]
            incomplete = sum(
                not cut and text.rstrip().endswith((":", ",", "-", "—"))
                for text, cut, _, _ in generated
            )
        trial = dict(
            gain=gain,
            kl=drift,
            formatChanges=changed,
            lengths=lengths_after,
            unfinished=incomplete,
        )
        info["tests"].append(trial)
        if (
            incomplete > 1
            or min(lengths_after) < 5
            or sum(lengths_after) > 0.9 * sum(plain)
        ):
            continue
        loss = (
            abs(sum(lengths_after) - sum(guided)) / sum(plain)
            + 0.1 * drift
            + 0.10 * incomplete
        )
        valid.append((loss, trial, edits))
    if not valid:
        return None, info
    _, best, edits = min(valid, key=lambda row: row[0])
    return dict(
        goal=goal,
        chosen=best,
        contrastPairs=len(DISCOVERY),
        calibrationCount=len(questions),
        controlCount=len(CONTINUATIONS),
        formatCount=len(FORMAT_PROBES),
        ranking=[dict(layer=e["layer"], channel=e["channel"]) for e in edits],
        edits=[dict(e, delta=e["delta"].tolist()) for e in edits],
    ), info


def _affinity(model, tok, q, goal, ids):
    """Per-token log-likelihood ratio on a fixed reply under the unedited model."""
    if not ids:
        return None
    y = torch.tensor(ids, device=model.device)

    def score(prompt):
        prefix = tok.encode(prompt, add_special_tokens=False)
        inputs = torch.tensor([prefix + ids[:-1]], device=model.device)
        h = model.model(input_ids=inputs, use_cache=False).last_hidden_state[
            0, -len(ids) :
        ]
        total = 0.0
        for start in range(0, len(ids), 32):
            z = model.lm_head(h[start : start + 32]).float()
            total += torch.nn.functional.cross_entropy(
                z, y[start : start + 32], reduction="sum"
            ).item()
        return -total / len(ids)

    return score(instructed(tok, q, goal)) - score(chat(tok, q))


def style_pairs(model, tok, goal, edits, questions, checks=False):
    a = generate_batch(model, tok, questions)
    with edited(model, edits):
        b = generate_batch(model, tok, questions)
    pairs = []
    for q, before, after in zip(questions, a, b, strict=True):
        row = {"prompt": q}
        for key, (text, cut, ids, stop) in (("before", before), ("after", after)):
            row[key] = text
            row[key + "Cut"] = cut
            row[key + "Count"] = len(ids)
            if not checks:
                row[key + "Affinity"] = (
                    _affinity(model, tok, q, goal, ids + stop) if ids else None
                )
        pairs.append(row)
    return pairs


def discover_style(model, tok, goal, progress):
    if not valid_goal(goal):
        raise ValueError("Invalid instruction")
    report, length = _length_search(model, tok, goal, progress)
    mode = "length" if report else "distribution"
    if not report:
        report = tune_style(model, tok, goal, progress)
    edits = report.pop("edits")
    source = active()
    patch = dict(
        format="axon.columns.v1",
        revision=source.revision if source else REVISION,
        sha256=source.sha256 if source else SHA256,
        edits=edits,
    )
    settings = dict(
        maxNewTokens=LIMIT,
        thinking=False,
        decoding="greedy",
        batchSize=BATCH_SIZE,
        stops=stops(model, tok),
        torch=str(torch.__version__),
        transformers=transformers.__version__,
        dtype=str(model.dtype),
        python=platform.python_version(),
        device=str(model.device),
    )

    def collect(prompts, stage):
        results = []
        for i in range(0, len(prompts), BATCH_SIZE):
            progress(stage, i, len(prompts))
            results += style_pairs(
                model, tok, goal, edits, prompts[i : i + BATCH_SIZE], stage == "checks"
            )
        progress(stage, len(prompts), len(prompts))
        return results

    examples = collect(EVALUATION, "generate")
    checks = collect([q for q, _ in CHECKS], "checks")
    for row, (_, expected) in zip(checks, CHECKS):
        row["expected"] = expected
    return dict(
        **report,
        lengthCalibration=length,
        target="style",
        mode=mode,
        patch=patch,
        settings=settings,
        examples=examples,
        checks=checks,
    )
