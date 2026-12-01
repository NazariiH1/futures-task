"""Part 1 end to end.  Usage: python run_all.py [FUT_raw_data.csv]

TY (US 10y note) is the primary future; RX (Euro-Bund) is the second one, run with the
same RollConfig. Tables and figures go to ./outputs/<ROOT>/.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from rollkit import plots
from rollkit.data import load_raw, generic_panel, contract_panel
from rollkit.metrics import rcr, sfar
from rollkit.positioning import build_oi
from rollkit.prices import build_continuous_price, distortion_report
from rollkit.roll import RollConfig, detect_rolls, held_contract, roll_zones, switch_days

CFG = RollConfig()


def analyze(raw: pd.DataFrame, root: str) -> None:
    out = Path("outputs") / root
    out.mkdir(parents=True, exist_ok=True)
    wide, quality = generic_panel(raw, root)
    cp = contract_panel(wide)
    days = wide.index

    # 1.1-1.2 roll definition vs volume crossover, FND and the Bloomberg generic switch
    rolls = detect_rolls(wide, cp, root, CFG)
    held = held_contract(rolls, days)
    zone = roll_zones(rolls, days, CFG)
    passed = ~(rolls.backstop | rolls.oi_reversal | rolls.end_not_reached
               | (rolls.next_to_front_vol_at_P < 0.5) | (rolls.S_to_E > 10))

    # 1.3 continuous price, 1.4 continuous OI
    px = build_continuous_price(wide, cp, held)
    oi = build_oi(wide, zone)

    # 1.5 robustness: prices on contract-switch days, OI on roll zones + release day
    sw = switch_days(rolls, days)
    price_m = pd.DataFrame({
        "raw_gen1": rcr(px["raw_gen1"].pct_change(), sw),
        "panama": rcr(px["panama"].pct_change(), sw),
        "true_held_contract": rcr(px["true_ret"], sw),
    }).T
    oi_zone = zone | zone.shift(1, fill_value=False)
    oi_m = pd.DataFrame({
        s: {**rcr(np.log(oi[s]).diff(), oi_zone, oi["accum_days"] if s == "roll_neutral" else None),
            **sfar(oi[s], oi_zone)}
        for s in ["gen1_oi", "total_oi", "roll_neutral"]}).T

    rolls.to_csv(out / "roll_table.csv", index=False)
    px.to_csv(out / "continuous_price.csv")
    oi.drop(columns="accum_days").to_csv(out / "continuous_oi.csv")
    price_m.to_csv(out / "metric_price.csv")
    oi_m.to_csv(out / "metric_oi.csv")
    plots.roll_anatomy(wide, cp, rolls.iloc[2], out / "fig_roll.png")
    plots.continuous_price(px, root, out / "fig_price.png")
    plots.continuous_oi(oi, root, out / "fig_oi.png")

    print(f"\n===== {root} =====")
    print("cleaning:", quality)
    print(rolls[["front", "next", "S", "C", "E", "P", "V", "FND", "G",
                 "S_to_E", "C_to_V", "C_to_FND", "C_to_G"]].to_string())
    print(f"cycles passing all checks: {passed.sum()}/{len(rolls)}; medians: "
          f"S->E {rolls.S_to_E.median()}, C->V {rolls.C_to_V.median()}, C->G {rolls.C_to_G.median()} tdays")
    print("\nprice distortion:\n", distortion_report(px).round(3).to_string())
    print("\nprice metric:\n", price_m.astype(float).round(3).to_string())
    print("\nOI metric:\n", oi_m.astype(float).round(3).to_string())


def main(path: str = "FUT_raw_data.csv"):
    pd.set_option("display.width", 200)
    raw = load_raw(path)
    for root in ("TY", "RX"):
        analyze(raw, root)


if __name__ == "__main__":
    main(*sys.argv[1:])
