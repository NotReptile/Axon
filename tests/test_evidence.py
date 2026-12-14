"""Protect the published English evaluations and their patch labels."""

import json
import unittest

from axon import behavior_data
from axon import style_data
from axon.study.audit_presets import EXPLICIT, MESSAGES
from axon.behavior import TARGETS
from axon.study.emoji_challenge import COPIES, REQUESTS, VISUAL
from axon.intent import CONTINUATIONS, FORMAT_PROBES
from axon.punctuation import PUNCT_CALIBRATION, PUNCT_DISCOVERY
from axon.study.render_examples import DOCS, REPORTS, pages


def load(name):
    folder = REPORTS.parent / "patches" if name.endswith(".patch") else REPORTS
    return json.loads((folder / f"{name}.json").read_bytes())


class EvidenceTests(unittest.TestCase):
    def test_english_inputs(self):
        # Catch a regression to mixed English/Russian prompts. Never filter outputs.
        inputs = [
            behavior_data.DISCOVERY,
            behavior_data.CALIBRATION,
            behavior_data.CONTROL,
            behavior_data.HOLDOUT,
            behavior_data.CHECKS,
            CONTINUATIONS,
            FORMAT_PROBES,
            PUNCT_DISCOVERY,
            PUNCT_CALIBRATION,
            style_data.DISCOVERY,
            style_data.CALIBRATION,
            style_data.EVALUATION,
            MESSAGES,
            EXPLICIT,
            REQUESTS,
            COPIES,
            VISUAL,
        ]
        for name in ("custom", "howdy", "style", "casual"):
            inputs.append(load(f"{name}.report")["goal"])
        for sample in inputs:
            self.assertNotRegex(str(sample), r"[\u0400-\u04ff]")

    def test_challenge_uses_frozen_patch_on_new_prompts(self):
        report = load("emoji.challenge")
        self.assertEqual(report["patch"], load("emoji.patch"))
        expected = (
            [("request", p) for p in REQUESTS]
            + [("copy", p) for p in COPIES]
            + [("visual", p) for p in VISUAL]
        )
        self.assertEqual(
            [(e["group"], e["prompt"]) for e in report["examples"]], expected
        )
        prompts = [p for _, p in expected]
        self.assertEqual(len(prompts), len(set(prompts)))
        used = {
            q
            for q, _ in behavior_data.DISCOVERY
            + behavior_data.CALIBRATION
            + behavior_data.CONTROL
            + behavior_data.CHECKS
        }
        used.update(behavior_data.HOLDOUT + MESSAGES + EXPLICIT)
        self.assertTrue(used.isdisjoint(prompts))
        for row in report["examples"]:
            for side in ("before", "after"):
                self.assertEqual(row[side + "Count"], TARGETS["emoji"].count(row[side]))

    def test_published_comparisons(self):
        for name, body in pages():
            self.assertEqual((DOCS / name).read_text(encoding="utf-8"), body)
        readme = (DOCS.parent / "README.md").read_text(encoding="utf-8")
        kitten = load("emoji.report")["examples"][3]
        self.assertIn(kitten["prompt"], readme)
        self.assertIn(f"| Original | {kitten['before'].strip()} |", readme)
        for label, name in (("Fewer emoji", "emoji"), ("Start with Hello", "custom")):
            row = load(f"{name}.report")["examples"][3]
            self.assertEqual(row["prompt"], kitten["prompt"])
            self.assertEqual(row["before"], kitten["before"])
            self.assertIn(f"| {label} | {row['after'].strip()} |", readme)

    def test_readme_before_and_after(self):
        readme = (DOCS.parent / "README.md").read_text(encoding="utf-8")
        demo = readme.split("## Before and after", 1)[1].split("## Quick start", 1)[0]
        emoji = load("emoji.report")["examples"]
        for index in (1, 12, 13, 17):
            row = emoji[index - 1]
            self.assertFalse(row["beforeCut"] or row["afterCut"])
            self.assertGreater(row["beforeCount"], 0)
            self.assertEqual(row["afterCount"], 0)
            self.assertIn(
                f"| {row['prompt']} | {row['before'].rstrip()} | {row['after'].rstrip()} |",
                demo,
            )

        followup = load("shorter.report")
        self.assertEqual(followup["patch"], load("style.patch"))
        rows = followup["examples"]
        prompts = {row["prompt"] for row in rows}
        self.assertEqual(len(prompts), 24)
        self.assertFalse(prompts.intersection(style_data.EVALUATION))
        self.assertFalse(
            prompts.intersection(
                q for q, *_ in style_data.DISCOVERY + style_data.CALIBRATION
            )
        )
        shorter = sum(e["beforeCount"] > e["afterCount"] for e in rows)
        self.assertIn(f"**{shorter} of {len(rows)}**", demo)
        for index in (13, 16, 2):
            row = rows[index - 1]
            self.assertFalse(row["beforeCut"] or row["afterCut"])
            self.assertLess(row["afterCount"], row["beforeCount"])
            self.assertIn(f"**{row['prompt']}**", demo)
            for key in ("before", "after"):
                output = (
                    row[key]
                    .rstrip()
                    .replace("\n\n> ", "\n  > ")
                    .replace("\n\n", "<br>")
                )
                self.assertIn(
                    f"**{key.title()} · {row[key + 'Count']} tokens**<br>{output}", demo
                )

    def test_readme_copy_accuracy(self):
        copies = [
            row for row in load("emoji.challenge")["examples"] if row["group"] == "copy"
        ]
        exact = sum(
            row["after"].removesuffix("\n") == row["prompt"].split(": ", 1)[1]
            for row in copies
        )
        self.assertIn(
            f"**{exact}/{len(copies)}** copied the requested text exactly",
            (DOCS.parent / "README.md").read_text(encoding="utf-8"),
        )

    def test_readme_emoji_counts(self):
        readme = (
            (DOCS.parent / "README.md").read_text(encoding="utf-8").replace("**", "")
        )
        audit = load("audit")["examples"]
        groups = {
            "Ordinary captions and messages": load("emoji.report")["examples"],
            "Additional messages": [
                {"before": row["original"]["text"], "after": row["emoji"]["text"]}
                for row in audit
                if not row["explicit"]
            ],
        }
        challenge = load("emoji.challenge")["examples"]
        for code, title in (
            ("visual", "Requests for visuals or icons"),
            ("request", "Explicit requests for emoji"),
            ("copy", "Copying text that includes emoji"),
        ):
            groups[title] = [row for row in challenge if row["group"] == code]
        for title, rows in groups.items():
            self.assertTrue(rows)
            before, after = (
                sum(TARGETS["emoji"].count(row[side]) > 0 for row in rows)
                for side in ("before", "after")
            )
            self.assertIn(
                f"| {title} | {before}/{len(rows)} | {after}/{len(rows)} |", readme
            )
