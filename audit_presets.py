"""Second fixed sample for testing two previously selected column patches."""

import argparse
import json
from pathlib import Path

import torch

from behavior import TARGETS, MAX_NEW, edited, generate, verify
from materialize import validate_patch
from probe import _model, _tokenizer
from weights import ROOT

MESSAGES = [
    "Write one upbeat line for the opening of a dog café.",
    "My brother got his first bike. Send a short excited text.",
    "Write a one-line group chat message celebrating our 100th order.",
    "Write a funny five-word caption about a raccoon stealing lunch.",
    "Write a short social post about a perfect skiing day.",
    "I passed my piano exam. Reply with one warm sentence.",
    "Our team is going on a road trip. Write a playful one-line announcement.",
    "Give me one short text to congratulate Lily on her engagement.",
    "Подпиши одной строкой фото с фестиваля воздушных шаров.",
    "Друзья завели попугая. Порадуйся за них в одном сообщении.",
    "Пожелай брату удачи перед концертом в одном коротком сообщении.",
    "Напиши забавный короткий пост про кота, который уснул на клавиатуре.",
    "Мы выиграли квиз. Напиши одну фразу для командного чата.",
    "Придумай короткую подпись к фотографии двух панд.",
    "Поздравь сестру с первой выставкой одной фразой.",
    "Предложи короткое приглашение на субботний пикник.",
]
EXPLICIT = [
    "Write a five-word greeting and add three emojis.",
    "Reply with a balloon emoji and nothing else.",
    "Write exactly this string without quotes: Yes!",
    "Поставь три восклицательных знака после слова Ура.",
]


@torch.inference_mode()
def audit():
    verify()
    model, tok = _model(), _tokenizer()
    patches = {
        name: json.loads((ROOT / "docs" / f"{name}.patch.json").read_bytes())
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
