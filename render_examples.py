"""Render the published emoji comparisons from the recorded model outputs."""

import json
from pathlib import Path

DOCS = Path(__file__).resolve().parent / "docs"


def section(title, rows):
    counts = [
        sum(row[side + "Count"] > 0 for row in rows) for side in ("before", "after")
    ]
    n = len(rows)
    lines = [
        f"## {title}",
        f"Replies containing emoji went from **{counts[0]}/{n}** to **{counts[1]}/{n}**.",
    ]
    for index, row in enumerate(rows, 1):
        lines.append(f"### {index}. {row['prompt']}")
        for side, label in (("before", "Original"), ("after", "Fewer emoji")):
            cut = " · token limit reached" if row[side + "Cut"] else ""
            lines.append(f"**{label}** · emoji count {row[side + 'Count']}{cut}")
            reply = "\n".join(line.rstrip() for line in row[side].rstrip().splitlines())
            lines.append(f"````text\n{reply}\n````")
    return "\n\n".join(lines)


def pages():
    report = json.loads((DOCS / "emoji.report.json").read_bytes())
    challenge = json.loads((DOCS / "emoji.challenge.json").read_bytes())
    if (
        report["patch"] != challenge["patch"]
        or report["settings"] != challenge["settings"]
    ):
        raise ValueError(
            "Check the patch and generation settings before comparing runs."
        )
    limit = report["settings"]["maxNewTokens"]
    intro = (
        f"Both runs use the same English prompt, greedy decoding and a limit of {limit} new tokens. "
        "Only the weights change. The counts include every reply, even at the token limit. "
        "The text below omits trailing whitespace on each line. Raw JSON preserves the model output."
    )
    yield (
        "examples.md",
        "\n\n".join(
            [
                "# Fewer emoji · paired replies",
                "[Axon](../README.md) · [Raw JSON](emoji.report.json) · [Challenge cases](emoji-challenge.md)",
                intro,
                section("Ordinary prompts", report["examples"]),
                section("Control questions", report["checks"]),
            ]
        )
        + "\n",
    )
    yield (
        "emoji-challenge.md",
        "\n\n".join(
            [
                "# Where emoji survive the patch",
                "[Axon](../README.md) · [Raw JSON](emoji.challenge.json) · [Ordinary prompts](examples.md)",
                intro,
                "These prompts were run after patch selection. They do not enter the main score. "
                "Keeping an emoji may be correct when the prompt asks for it. Removing one may break the task.",
                *[
                    section(
                        title, [e for e in challenge["examples"] if e["group"] == group]
                    )
                    for group, title in (
                        ("request", "Direct requests"),
                        ("copy", "Exact copies"),
                        ("visual", "Visual formats"),
                    )
                ],
            ]
        )
        + "\n",
    )


if __name__ == "__main__":
    for name, body in pages():
        (DOCS / name).write_text(body, encoding="utf-8", newline="\n")
