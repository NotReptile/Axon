"""Patch compatibility, text-change categories and end-to-end recorded evidence."""

from copy import deepcopy
import json
from types import SimpleNamespace
import unittest

from axon.behavior import TARGETS, text_changes
from axon.behavior_data import CHECKS, HOLDOUT
from axon.compose import Conflict, combine, patch_id, read_patch
from axon.materialize import validate_patch
from axon.server import Catalog
from axon.weights import ROOT, REVISION, SHA256


def get_patch(name):
    return read_patch(ROOT / "examples" / "patches" / f"{name}.patch.json")


def report(name):
    return json.loads(
        (ROOT / "examples" / "reports" / f"{name}.report.json").read_bytes()
    )


class CompositionTests(unittest.TestCase):
    def test_combine_is_order_independent_and_deduplicates(self):
        a, b = get_patch("emoji"), get_patch("custom")
        originals = deepcopy([a, b])
        result = combine([a, b])
        self.assertEqual(combine([b, a, a]), result)
        self.assertEqual(len(validate_patch(result)), 3)
        self.assertEqual(len(result["components"]), 2)
        self.assertEqual([a, b], originals)
        self.assertTrue(any("delta" in row for row in result["edits"]))

    def test_conflicts_abort_both_directions(self):
        a, b = get_patch("custom"), get_patch("howdy")
        for inputs in ([a, b], [b, a]):
            with self.assertRaisesRegex(Conflict, "layer 21, channel 45"):
                combine(inputs)
        c = get_patch("emoji")
        d = deepcopy(c)
        d["edits"][0]["scale"] = -1
        with self.assertRaises(Conflict):
            combine([c, d])

    def test_all_conflicts_identify_compatible_groups(self):
        a = get_patch("emoji")
        compatible = dict(a, edits=a["edits"][:1])
        different = deepcopy(a)
        for row in different["edits"]:
            row["scale"] = -1
        unrelated = get_patch("exclamation")
        with self.assertRaises(Conflict) as caught:
            combine([a, compatible, different, unrelated])
        first, second = caught.exception.conflicts
        self.assertEqual((first["layer"], first["channel"]), (19, 1024))
        self.assertEqual((second["layer"], second["channel"]), (23, 251))
        self.assertEqual(
            first["groups"],
            [[patch_id(a), patch_id(compatible)], [patch_id(different)]],
        )
        self.assertEqual(second["groups"], [[patch_id(a)], [patch_id(different)]])
        self.assertEqual(
            combine([a, compatible, unrelated])["edits"],
            combine([a, unrelated])["edits"],
        )

    def test_incompatible_inputs(self):
        a = get_patch("emoji")
        for other in (
            dict(a, revision="different"),
            dict(a, sha256="wrong"),
            dict(a, edits=[]),
        ):
            with self.assertRaises(ValueError):
                combine([a, other])
        with self.assertRaises(ValueError):
            combine([a])

    def test_catalog_retains_search_results_for_the_same_target(self):
        source = SimpleNamespace(
            bundled=False,
            layers=24,
            width=3584,
            hidden=1024,
            revision=REVISION,
            sha256=SHA256,
        )
        catalog = Catalog(source, [ROOT / "examples/patches/emoji.patch.json"])
        for name in ("style", "casual"):
            catalog.add(get_patch(name), "style", name)
        keys = [item["id"] for item in catalog.options()]
        self.assertEqual(len(keys), 3)
        self.assertEqual(len(catalog.compose(keys)["edits"]), 12)
        with self.assertRaises(KeyError):
            catalog.compose([keys[0], "unknown"])
        with self.assertRaises(ValueError):
            catalog.compose([keys[0], keys[0]])

    def test_graphemes_and_whitespace(self):
        pairs = [
            ("OK 🎈\n", "OK 🎈\n"),
            ("Hi 👨‍👩‍👧‍👦👍🏽🇨🇦1️⃣", "Hi"),
            ("Hello\n", " Hello "),
            ("Ok!", "Ok."),
            ("Hi!", "Hi"),
            ("Ok", "OK"),
        ]
        rows = [dict(before=a, after=b) for a, b in pairs]
        self.assertEqual(text_changes(rows), dict(identical=1, symbolsOnly=2, other=3))
        self.assertEqual(
            text_changes(rows, tuple(TARGETS)),
            dict(identical=1, symbolsOnly=3, other=2),
        )

    def test_raw_replies_match_published_metrics(self):
        joint = report("combined")
        self.assertEqual(combine([get_patch(k) for k in TARGETS]), joint["patch"])
        self.assertEqual(joint["patch"], get_patch("combined"))
        self.assertEqual([e["prompt"] for e in joint["examples"]], HOLDOUT)
        self.assertEqual(
            [(e["prompt"], e["expected"]) for e in joint["checks"]], CHECKS
        )
        for row in joint["examples"] + joint["checks"]:
            for side in ("before", "after"):
                self.assertEqual(
                    row[side + "Counts"],
                    {k: t.count(row[side]) for k, t in TARGETS.items()},
                )
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for name in (*TARGETS, "combined"):
            r = report(name)
            self.assertEqual(
                [e["before"] for e in r["examples"]],
                [e["before"] for e in joint["examples"]],
            )
            changes = text_changes(
                r["examples"], tuple(TARGETS) if name == "combined" else (name,)
            )
            self.assertEqual(r["textChanges"], changes)
            counts = {
                k: {
                    side: sum(t.count(e[side]) > 0 for e in r["examples"])
                    for side in ("before", "after")
                }
                for k, t in TARGETS.items()
            }
            if name == "combined":
                self.assertEqual(r["metrics"], counts)
            cells = [f"{c['before']} → {c['after']}" for c in counts.values()]
            cells.extend(str(v) for v in changes.values())
            self.assertIn(
                f"](examples/reports/{name}.report.json) | " + " | ".join(cells) + " |",
                readme,
            )
