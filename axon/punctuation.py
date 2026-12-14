"""Discover exclamation-mark edits at actual punctuation boundaries."""

from axon.behavior_data import CALIBRATION, DISCOVERY


def _before_mark(pairs):
    # The shared style prompts sometimes already end in punctuation. In that case,
    # predicting the *next* token would mostly measure what comes after the mark.
    return [(q, p.rstrip("!！")) for q, p in pairs if p.rstrip("!！")]


PUNCT_DISCOVERY = _before_mark(DISCOVERY)
PUNCT_CALIBRATION = _before_mark(CALIBRATION) + [
    ("A friend got a promotion. Congratulate them.", "That's amazing news"),
    ("React to our rescue of a lost dog.", "What a happy ending"),
    ("Send a greeting from Paris.", "Bonjour from Paris"),
    ("Welcome a new neighbor.", "Welcome to the neighborhood"),
    ("Wish the students a nice break.", "Enjoy your vacation"),
    ("Wish your friends luck.", "Good luck to you all"),
    ("Send a wish to your mom.", "I love you, Mom"),
    ("Say hi to someone arriving at the airport.", "Hey, welcome back"),
    ("Cheer on the home team.", "Go team"),
]


def _mark_ids(tok, target):
    """Include merged tokens like '!!' without targeting whitespace or quotes."""
    return sorted(
        {
            token
            for sign in "!！"
            for space in ("", " ")
            for suffix in ("", "!", "!!", "\n", "\n\n", '"')
            for token in tok.encode(space + sign + suffix, add_special_tokens=False)
            if target.count(tok.decode([token]))
        }
    )


def tune_punctuation(model, tok, target, progress):
    from axon.behavior import tune_scales

    # Calibrate with ordinary prompts. Prefer the smallest tested set that
    # removes at least 98% of next-token mass and passes the shared KL limit.
    return tune_scales(
        model,
        tok,
        target,
        progress,
        ids=_mark_ids(tok, target),
        discovery=PUNCT_DISCOVERY,
        calibration=PUNCT_CALIBRATION,
        goal=0.02,
        rank_by_ablation=True,
    )
