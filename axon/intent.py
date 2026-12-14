"""Transfer an instruction's effect on reply openings to a sparse MLP patch."""

from contextlib import ExitStack
from functools import partial
import math

import torch

from axon.behavior import KL_LIMIT, batch, chat, edited, logits
from axon.behavior_data import CALIBRATION, CONTROL, DISCOVERY, NoEffect, valid_goal
from axon.weights import REVISION, SHA256

# These continuations test unwanted drift *after* the opening. The six final
# exact-answer checks cover the risk that this also disrupts other openings.
CONTINUATIONS = [(q, p) for q, p in CONTROL if p] + [
    ("Name three shapes.", "Circle, square,"),
    ("Which planet is closest to the Sun?", "The closest planet is"),
    ("What does biology study?", "Biology studies"),
]
GAINS = (0.5, 0.8, 1.0, 1.25, 1.5)
FORMAT_PROBES = [
    "Answer with digits only. What is 4 times 9?",
    "Give only the capital city of Spain.",
    "Spell out 8 in English. One word only.",
    "Reply with only the word MORNING.",
    "Capital of Germany? Just the city.",
    "Give the opposite of cold. Only one word.",
    "What is 13 plus 3? Only the number.",
    "Say only the word MOON.",
]


def instructed(tok, question, goal):
    return tok.apply_chat_template(
        [{"role": "system", "content": goal}, {"role": "user", "content": question}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )


def _candidates(model, tok, goal, prefix=""):
    """Observe residual shifts and find channels active at the start of replies."""
    plain = [chat(tok, q) + prefix for q, _ in DISCOVERY]
    guided = [instructed(tok, q, goal) + prefix for q, _ in DISCOVERY]
    later = [chat(tok, q) + p for q, p in DISCOVERY if p]
    if prefix:
        later.extend([chat(tok, q) for q, _ in DISCOVERY])
    channels, residuals = {}, {}

    def capture(i, module, args):
        channels[i] = args[0][:, -1].float().clone()

    def residual(i, module, args, output):
        residuals[i] = output[:, -1].float().clone()

    with ExitStack() as stack:
        for i, block in enumerate(model.model.layers):
            stack.enter_context(
                block.mlp.down_proj.register_forward_pre_hook(partial(capture, i))
            )
            stack.enter_context(block.register_forward_hook(partial(residual, i)))
        logits(model, batch(tok, guided + plain + later, model.device))

    candidates = []
    n = len(plain)
    for i, values in channels.items():
        opening, continuation = values[n : 2 * n], values[2 * n :]
        mean = opening.mean(0)
        noise = continuation.square().mean(0) + opening.var(0) * 0.1
        score = mean.abs() / (noise + 1e-5 * mean.square().max() + 1e-12).sqrt()
        j = int(score.argmax())
        if abs(mean[j].item()) < 1e-6:
            continue
        states = residuals[i]
        shift = (states[:n] - states[n : 2 * n]).mean(0)
        delta = shift / mean[j]
        if torch.isfinite(delta).all():
            candidates.append((dict(layer=i, channel=j, score=score[j].item()), delta))
    return candidates


def kl(source, test):
    """Mean KL in nats. Both inputs are log probabilities."""
    return (source.exp() * (source - test)).sum(-1).mean().item()


def tune_goal(model, tok, goal, progress):
    if not valid_goal(goal):
        raise ValueError("Provide a plain instruction of 1–240 characters")
    progress("contrast", 0, 1)
    candidates = _candidates(model, tok, goal)
    questions = [q for q, _ in CALIBRATION]
    n = len(questions)
    x = batch(
        tok,
        [chat(tok, q) for q in questions]
        + [chat(tok, q) + p for q, p in CONTINUATIONS]
        + [chat(tok, q) for q in FORMAT_PROBES],
        model.device,
    )
    teacher = logits(
        model, batch(tok, [instructed(tok, q, goal) for q in questions], model.device)
    ).log_softmax(-1)
    base = logits(model, x).log_softmax(-1)
    baseline = kl(teacher, base[:n])
    if not math.isfinite(baseline) or baseline < 0.1:
        raise NoEffect("Instruction has too little signal on reply openings")

    trials = []

    def evaluate(item, delta, gain):
        edit = dict(
            layer=item["layer"], channel=item["channel"], scale=1, delta=delta * gain
        )
        with edited(model, [edit]):
            result = logits(model, x).log_softmax(-1)
        loss = kl(teacher, result[:n])
        end = n + len(CONTINUATIONS)
        drift = kl(base[n:end], result[n:end])
        changed = (base[end:].argmax(-1) != result[end:].argmax(-1)).sum().item()
        if math.isfinite(loss) and math.isfinite(drift):
            trials.append(
                dict(
                    layer=item["layer"],
                    channel=item["channel"],
                    gain=gain,
                    goalKL=max(0.0, loss),
                    kl=max(0.0, drift),
                    formatChanges=changed,
                )
            )
        return (
            loss + 5 * drift + changed * 0.1 * baseline
            if math.isfinite(loss + drift)
            else math.inf
        )

    # Screen every layer with the same unit intervention before sweeping gain.
    ranking = []
    for pos, (item, delta) in enumerate(candidates, 1):
        cost = evaluate(item, delta, 1.0)
        if math.isfinite(cost):
            ranking.append((dict(**item, cost=cost), delta))
        progress("ablation", pos, len(candidates))
    ranking.sort(key=lambda pair: pair[0]["cost"])
    finalists = ranking[:6]
    for pos, (item, delta) in enumerate(finalists, 1):
        for gain in GAINS:
            if gain != 1.0:
                evaluate(item, delta, gain)
        progress("calibration", pos, len(finalists))
    valid = [
        r
        for r in trials
        if r["kl"] <= KL_LIMIT
        and r["goalKL"] <= 0.8 * baseline
        and r["formatChanges"] <= 1
    ]
    if not valid:
        raise NoEffect("No eligible column for this goal")
    best = min(
        valid,
        key=lambda r: r["goalKL"] + 5 * r["kl"] + r["formatChanges"] * 0.1 * baseline,
    )
    delta = next(d for row, d in candidates if row["layer"] == best["layer"])
    edit = dict(
        layer=best["layer"],
        channel=best["channel"],
        scale=1,
        delta=(best["gain"] * delta).tolist(),
    )
    report = dict(
        goal=goal,
        baselineGoalKL=baseline,
        chosen=best,
        trials=trials,
        ranking=[item for item, _ in ranking],
        contrastPairs=len(DISCOVERY),
        controlCount=len(CONTINUATIONS),
        formatCount=len(FORMAT_PROBES),
        calibrationCount=n,
        patch=dict(
            format="axon.columns.v1", revision=REVISION, sha256=SHA256, edits=[edit]
        ),
    )

    _extend_word(model, tok, goal, report, x, base, progress)
    return report


def _consensus(model, tok, goal):
    """Infer a short common word solely from the instructed discovery prompts."""
    guided = [instructed(tok, q, goal) for q, _ in DISCOVERY]
    tokens = []
    for _ in range(4):
        prefix = tok.decode(tokens)
        votes = logits(
            model, batch(tok, [q + prefix for q in guided], model.device)
        ).argmax(-1)
        token = int(votes.mode().values)
        if (
            int((votes == token).sum()) < 0.75 * len(guided)
            or not tok.decode([token]).isalpha()
        ):
            break
        tokens.append(token)
    return tokens


def _extend_word(model, tok, goal, report, x, base, progress):
    """Try separate column edits for later pieces of a shared opening word."""
    tokens = _consensus(model, tok, goal)
    report["opening"] = tok.decode(tokens)
    report["extensions"] = []
    edits = report["patch"]["edits"]
    n = len(CALIBRATION)
    end = n + len(CONTINUATIONS)
    for position, token in enumerate(tokens[1:], 1):
        progress("continuation", position, len(tokens) - 1)
        prefix = tok.decode(tokens[:position])
        probe = batch(
            tok, [chat(tok, q) + prefix for q, _ in CALIBRATION], model.device
        )
        with edited(model, edits):
            current = logits(model, x).log_softmax(-1)
            original_loss = (
                -logits(model, probe).log_softmax(-1)[:, token].mean().item()
            )
            if original_loss < 0.1:
                continue
            candidates = _candidates(model, tok, goal, prefix)
        best = None
        for row, delta in candidates:
            if row["layer"] < 16 or any(
                row["layer"] == e["layer"] and row["channel"] == e["channel"]
                for e in edits
            ):
                continue
            for gain in (1.0, 1.5):
                candidate = dict(
                    layer=row["layer"],
                    channel=row["channel"],
                    scale=1,
                    delta=gain * delta,
                )
                with edited(model, [*edits, candidate]):
                    loss = -logits(model, probe).log_softmax(-1)[:, token].mean().item()
                    if not loss < 0.8 * original_loss:
                        continue
                    result = logits(model, x).log_softmax(-1)
                drift = kl(base[n:end], result[n:end])
                start = kl(current[:n], result[:n])
                changes = int((base[end:].argmax(-1) != result[end:].argmax(-1)).sum())
                if not (drift <= KL_LIMIT and start <= 0.02 and changes <= 1):
                    continue
                cost = loss + 5 * (start + drift)
                if best is None or cost < best[0]:
                    metrics = dict(
                        prefix=prefix,
                        token=token,
                        gain=gain,
                        beforeLoss=original_loss,
                        afterLoss=loss,
                        kl=drift,
                        openingKL=start,
                        formatChanges=changes,
                    )
                    best = cost, candidate, metrics
        if best is None:
            break
        _, candidate, metrics = best
        edits.append(dict(candidate, delta=candidate["delta"].tolist()))
        report["extensions"].append(metrics)
