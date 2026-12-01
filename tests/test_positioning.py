import numpy as np

from rollkit.positioning import build_oi
from rollkit.roll import roll_zones


def test_oi_roll_invariance(setup):
    wide, _, rolls, _ = setup
    oi = build_oi(wide, roll_zones(rolls, wide.index))
    assert oi["gen1_oi"].min() < 0.1 * oi["gen1_oi"].max()            # naive collapses
    assert oi["total_oi"].max() / oi["total_oi"].iloc[0] > 1.1        # hump visible
    assert np.allclose(oi["roll_neutral"], oi["roll_neutral"].iloc[0], rtol=0.02)  # flat
