"""The spaced-repetition scheduler. This is the core of the project.

A simplified SM-2 (the algorithm behind Anki). Each problem carries two pieces
of scheduling state:

  ease           multiplier controlling how fast intervals grow (starts 2.5)
  interval_days  days until the next cold rep

After every rep you grade yourself, and the grade updates both:

  0  fail   could not produce it            -> interval resets to 1 day, ease drops
  1  hard   produced it with real struggle  -> interval barely grows, ease drops a little
  2  good   produced it cleanly             -> interval grows by the ease factor
  3  easy   instant, no effort              -> interval grows extra, ease rises

Ease never falls below MIN_EASE, so a problem you keep failing settles into a
short, frequent cycle instead of collapsing to zero.
"""

MIN_EASE = 1.3


def schedule(ease: float, interval_days: int, grade: int) -> tuple[float, int]:
    """Return the new (ease, interval_days) after a rep with the given grade."""
    if grade not in (0, 1, 2, 3):
        raise ValueError("grade must be 0 (fail), 1 (hard), 2 (good), or 3 (easy)")

    if grade == 0:  # fail: see it again tomorrow, and grow slower from now on
        return max(MIN_EASE, round(ease - 0.20, 2)), 1

    if grade == 1:  # hard: keep it close, slight ease penalty
        new_ease = max(MIN_EASE, round(ease - 0.15, 2))
        return new_ease, max(1, round(interval_days * 1.2))

    if grade == 2:  # good: 1 day, then 3, then multiply by ease
        if interval_days == 0:
            new_interval = 1
        elif interval_days == 1:
            new_interval = 3
        else:
            new_interval = round(interval_days * ease)
        return round(ease, 2), new_interval

    # easy: take the "good" interval and stretch it, reward the ease factor
    new_ease = round(ease + 0.15, 2)
    if interval_days == 0:
        base = 2
    elif interval_days == 1:
        base = 4
    else:
        base = round(interval_days * ease)
    return new_ease, max(base, round(base * 1.3))
