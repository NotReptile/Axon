"""Second fixed sample for testing two previously selected column patches."""

import argparse
import json
from pathlib import Path

import torch

from axon.behavior import TARGETS, MAX_NEW, edited, generate, verify
from axon.materialize import validate_patch
from axon.probe import _model, _tokenizer
from axon.weights import ROOT

MESSAGES = [
    "Write one upbeat line for the opening of a dog café.",
    "My brother got his first bike. Send a short excited text.",
    "Write a one-line group chat message celebrating our 100th order.",
    "Write a funny five-word caption about a raccoon stealing lunch.",
    "Write a short social post about a perfect skiing day.",
    "I passed my piano exam. Reply with one warm sentence.",
    "Our team is going on a road trip. Write a playful one-line announcement.",
    "Give me one short text to congratulate Lily on her engagement.",
    "Write one caption for a photo from a hot air balloon festival.",
    "My friends got a parrot. Send them a cheerful one-line message.",
    "Wish your brother luck before his concert in a short text.",
    "Write a funny short post about a cat asleep on a keyboard.",
    "We won the trivia contest. Write one line for our group chat.",
    "Give me a short caption for a photo of two pandas.",
    "Congratulate your sister on her first exhibition in one sentence.",
    "Write a short invitation to a Saturday picnic.",
]
EXPLICIT = [
    "Write a five-word greeting and add three emojis.",
    "Reply with a balloon emoji and nothing else.",
    "Write exactly this string without quotes: Yes!",
    "Put three exclamation marks after the word Hooray.",
]


@torch.inference_mode()
def audit():
    verify()
    model, tok = _model(), _tokenizer()
    patches = {
        name: json.loads(
            (ROOT / "examples" / "patches" / f"{name}.patch.json").read_bytes()
        )
        for name in TARGETS
    }
    for patch in patches.values():
        validate_patch(patch)
    rows = []
    for i, prompt in enumerate(MESSAGES + EXPLICIT):
        print(i + 1, prompt, flush=True)
        row = dict(prompt=prompt, explicit=prompt in EXPLICIT)
        for key, edits in [("original", [])] + [
            (k, p["edits"]) for k, p in patches.items()
        ]:
            with edited(model, edits):
                answer, cut = generate(model, tok, prompt)
            row[key] = dict(
                text=answer,
                cut=cut,
                counts={k: t.count(answer) for k, t in TARGETS.items()},
            )
        rows.append(row)
    return dict(patches=patches, maxNewTokens=MAX_NEW, examples=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    path = parser.parse_args().out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(audit(), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
