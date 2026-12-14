"""Render the published comparisons from the recorded model outputs."""

import json
from axon.weights import ROOT

DOCS = ROOT / "docs"
REPORTS = ROOT / "examples" / "reports"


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


def shorter_page(report):
    rows = report["examples"]
    settings = report["settings"]
    shorter = sum(e["afterCount"] < e["beforeCount"] for e in rows)
    longer = sum(e["afterCount"] > e["beforeCount"] for e in rows)
    same = len(rows) - shorter - longer
    cuts = [sum(e[key] for e in rows) for key in ("beforeCut", "afterCut")]
    lines = [
        "# Shorter replies · all follow-up examples",
        "[Axon](../README.md#shorter-replies) · [Raw JSON](../examples/reports/shorter.report.json) · [Patch](../examples/patches/style.patch.json)",
        f"These {len(rows)} prompts were run after the [original evaluation](../examples/reports/style.report.json). "
        "Both versions received the same user message without a style instruction. "
        f"Decoding was greedy in batches of {settings['batchSize']} with a cap of {settings['maxNewTokens']} tokens per reply.",
        f"**{shorter} shorter · {same} same length · {longer} longer**. "
        f"The cap was reached in {cuts[0]} original and {cuts[1]} edited replies. "
        "The counts include partial answers. Shorter replies can lose information or change meaning. "
        "These model outputs may contain factual errors.",
    ]
    for index, row in enumerate(rows, 1):
        lines.append(f"## {index}. {row['prompt']}")
        for key, label in (("before", "Before"), ("after", "After")):
            n = row[key + "Count"]
            unit = "token" if n == 1 else "tokens"
            cut = " · token limit reached" if row[key + "Cut"] else ""
            lines.append(f"**{label} · {n} {unit}{cut}**")
            # Quote each line so generated prose wraps on narrow screens.
            lines.append(
                "\n".join(
                    ("> " + line).rstrip() for line in row[key].rstrip().splitlines()
                )
            )
    return "\n\n".join(lines) + "\n"


def pages():
    shorter = json.loads((REPORTS / "shorter.report.json").read_bytes())
    original = json.loads((REPORTS / "style.report.json").read_bytes())
    if any(shorter[key] != original[key] for key in ("patch", "settings", "goal")):
        raise ValueError(
            "The shorter examples must use the original patch and settings."
        )
    yield "shorter.md", shorter_page(shorter)
    report = json.loads((REPORTS / "emoji.report.json").read_bytes())
    challenge = json.loads((REPORTS / "emoji.challenge.json").read_bytes())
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
    changes = report["textChanges"]
    yield (
        "examples.md",
        "\n\n".join(
            [
                "# Fewer emoji · paired replies",
                "[Axon](../README.md) · [Raw JSON](../examples/reports/emoji.report.json) · [Challenge cases](emoji-challenge.md)",
                intro,
                f"Of the 20 ordinary pairs, **{changes['identical']}** were identical, "
                f"**{changes['symbolsOnly']}** changed only emoji or whitespace, and "
                f"**{changes['other']}** changed other text. [Scoring rules](method.md#text-changes)",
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
                "[Axon](../README.md) · [Raw JSON](../examples/reports/emoji.challenge.json) · [Ordinary prompts](examples.md)",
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
