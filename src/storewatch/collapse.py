"""Hold removals when most of a catalogue vanishes at once.

A store or job board can answer successfully with an empty or badly short list:
maintenance mode, an outage, a half-loaded index. On 2026-11-20 Apple's review
feed did exactly this, answering empty pages for apps with thousands of reviews.
Believed at face value, one such answer turns every missing item into a billed
"removed" or "closed" change row, and the next good answer bills them all again
as new.

So a sudden collapse is held on first sighting: no removals are reported and
the missing items stay remembered, as for a partial read. If the next run sees
the same collapse it is real, and the removals are reported then.
"""

from __future__ import annotations

from enum import StrEnum

MIN_PREVIOUS = 10  # smaller catalogues swing by half legitimately
KEEP_SHARE = 0.5  # fewer than half the previous items is a collapse
HELD_KEY = "removals_held_at"
HELD_REASON = (
    "most items disappeared since the last run; removals are held until the next run "
    "confirms it, and none were charged"
)


class Drop(StrEnum):
    TRUST = "trust"  # nothing unusual: a complete read is believed
    HOLD = "hold"  # first sighting of a collapse: treat the read as partial
    CONFIRM = "confirm"  # seen twice in a row: the collapse is real


def check_drop(previous_count: int, current_count: int, held_before: bool) -> Drop:
    if previous_count >= MIN_PREVIOUS and current_count < previous_count * KEEP_SHARE:
        return Drop.CONFIRM if held_before else Drop.HOLD
    return Drop.TRUST
