import pandas as pd

from conftest import synthetic
from rollkit.data import contract_panel
from rollkit.roll import (RollConfig, detect_rolls, held_contract, roll_zones,
                          switch_days, first_notice_day)


def test_roll_dates(setup):
    wide, _, rolls, _ = setup
    days = wide.index
    assert len(rolls) == 1
    r = rolls.iloc[0]
    assert days.get_loc(r["S"]) < days.get_loc(r["C"]) < days.get_loc(r["E"])
    assert days.get_loc(r["C"]) in (22, 23)                       # middle of migration
    assert days.get_loc(r["P"]) == days.get_loc(r["C"]) + 1        # one-day OI lag
    assert r["G"] == days[40] and not r["backstop"] and not r["end_not_reached"]


def test_backstop_when_roll_too_late():
    wide, _ = synthetic(switch_at=24, roll=(20, 40))  # migration not done before expiry
    cp = contract_panel(wide)
    r = detect_rolls(wide, cp, "TY", RollConfig()).iloc[0]
    assert r["backstop"] and r["P"] == wide.index[23]


def test_first_notice_day():
    days = pd.bdate_range("2024-05-01", "2024-06-30")
    assert first_notice_day("TYU24", "TY", pd.bdate_range("2024-08-01", "2024-09-30")) == pd.Timestamp("2024-08-30")
    assert pd.isna(first_notice_day("RXU24", "RX", days))


def test_held_contract_and_zones(setup):
    wide, _, rolls, _ = setup
    days, P = wide.index, rolls.iloc[0]["P"]
    held = held_contract(rolls, days)
    assert (held[days <= P] == "TYH24").all() and (held[days > P] == "TYM24").all()
    zone = roll_zones(rolls, days)
    assert zone[rolls.iloc[0]["C"]] and zone[rolls.iloc[0]["G"]] and not zone.iloc[0]
    sw = switch_days(rolls, days)
    assert sw.sum() == 2
