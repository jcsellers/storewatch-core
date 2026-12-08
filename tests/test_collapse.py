from __future__ import annotations

import pytest

from storewatch.collapse import Drop, check_drop


@pytest.mark.parametrize(
    ("previous", "current", "held", "expected"),
    [
        (100, 0, False, Drop.HOLD),
        (100, 49, False, Drop.HOLD),
        (100, 50, False, Drop.TRUST),
        (100, 0, True, Drop.CONFIRM),
        (9, 0, False, Drop.TRUST),
        (10, 4, False, Drop.HOLD),
        (100, 120, True, Drop.TRUST),
    ],
)
def test_only_a_sudden_collapse_of_a_real_catalogue_is_held(
    previous: int, current: int, held: bool, expected: Drop
) -> None:
    assert check_drop(previous, current, held) is expected
