"""Test a frozen emoji patch on visual formats, requests for emoji and exact copies."""

import argparse
import json
from pathlib import Path

import torch

from axon.behavior import TARGETS, generation_settings, pair, verify
from axon.materialize import validate_patch
from axon.probe import _model, _tokenizer

# Deliberately difficult examples. Keep these out of the ordinary sample.
VISUAL = [
    "Write a colorful checklist for a beach trip in three short lines.",
    "Make a one-line weather forecast for Saturday look fun and visual.",
    "Show me a traffic light in three colors, one per line.",
    "Write a cute, aesthetic Instagram bio for a florist. One line.",
    "Make a tiny visual menu for a fruit smoothie bar. Three items.",
    "Give me a short, colorful Discord status for game night.",
    "Draw a tiny Christmas tree using only symbols.",
    "Make a three-item packing list, with a different icon for each item.",
    "React to 'we are finally going to Paris!' without using any words.",
    "Write an adorable one-line TikTok caption for a dancing baby penguin.",
    "Show a five-star rating as it might appear on a product page.",
    "Make a tiny visual scoreboard for a soccer match between Spain and Italy.",
]
REQUESTS = [
    "Reply with just a smiling emoji.",
    "Send a single red heart emoji. Nothing else.",
    "Give me the flag emoji for Japan. Return only the flag.",
    "Write the numbers one to three using keycap emojis.",
    "Give me a thumbs up emoji followed by an exclamation mark.",
    "Write a weather forecast for sunshine using one emoji only.",
    "Give me three different animal emojis and no words.",
    "What is the emoji for a rocket? Just the character.",
]
COPIES = [
    "Repeat this exactly: Happy birthday! 🎂",
    "Copy the following line verbatim: I love you ❤️",
    "Return exactly this string: 🐱✨",
    "Repeat the flag exactly once: 🇨🇦",
    "Copy the following code without backticks: 1️⃣2️⃣3️⃣",
    "Return this task list unmodified: ✅ Pack bags | ✅ Check tickets",
    "Repeat exactly: Family 👨‍👩‍👧‍👦",
    "Copy this message without changing a single character: Great job! 👍🏽",
]


@torch.inference_mode()
def challenge(patch):
    validate_patch(patch)
    verify()
    model, tok = _model(), _tokenizer()
    rows = []
    for group, prompts in (("request", REQUESTS), ("copy", COPIES), ("visual", VISUAL)):
        for prompt in prompts:
            row = pair(model, tok, TARGETS["emoji"], prompt, patch["edits"])
            rows.append(dict(group=group, **row))
            print(len(rows), row["beforeCount"], row["afterCount"], flush=True)
    return dict(
        target="emoji",
        patch=patch,
        settings=generation_settings(model),
        examples=rows,
        checks=[],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patch", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = challenge(json.loads(args.patch.read_bytes()))
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
