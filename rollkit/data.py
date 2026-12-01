from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

MONTH_CODES = "FGHJKMNQUVXZ"
FIELDS = ["PX_LAST", "PX_HIGH", "PX_LOW", "PX_VOLUME", "OPEN_INT"]


@dataclass(frozen=True)
class Contract:
    root: str
    month: int  # 1..12
    year: int  # 4-digit

    @property
    def code(self) -> str:
        return f"{self.root}{MONTH_CODES[self.month - 1]}{self.year % 100:02d}"

    @property
    def sort_key(self) -> int:
        return self.year * 12 + self.month


def parse_ticker(ticker: str, root: str) -> Contract:
    """'TYZ20' / 'TYZ5' / 'G H20' -> Contract(root, month, year)."""
    t = ticker.strip()
    if not t.startswith(root):
        raise ValueError(f"ticker {ticker!r} does not start with root {root!r}")
    rest = t[len(root):].strip()
    month_letter, year_digits = rest[0], rest[1:]
    if month_letter not in MONTH_CODES or not year_digits.isdigit():
        raise ValueError(f"cannot parse ticker {ticker!r}")
    month = MONTH_CODES.index(month_letter) + 1
    if len(year_digits) == 2:
        year = 2000 + int(year_digits)
    elif len(year_digits) == 1:
        # one-digit year: Bloomberg only uses it for the current decade (sample is 2019-2029)
        year = 2020 + int(year_digits)
    else:
        raise ValueError(f"unexpected year in {ticker!r}")
    return Contract(root, month, year)


def load_raw(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["DATE"])
    df["FUT_CUR_GEN_TICKER"] = df["FUT_CUR_GEN_TICKER"].str.strip()
    return df


def trading_days(raw_root: pd.DataFrame, ranks=(1, 2)) -> pd.DatetimeIndex:
    sub = raw_root[raw_root["GEN_RANK"].isin(ranks)]
    wide = sub.pivot(index="DATE", columns="GEN_RANK",
                     values=["PX_LAST", "PX_VOLUME", "OPEN_INT", "FUT_AGGTE_OPEN_INT"])
    wide = wide.sort_index()
    same_as_prev = (wide.fillna(-1) == wide.shift().fillna(-1)).all(axis=1)
    weekday = wide.index.weekday < 5
    keep = weekday & ~same_as_prev.values
    return wide.index[keep]


def generic_panel(raw: pd.DataFrame, root: str, ranks=(1, 2)) -> tuple[pd.DataFrame, dict]:
    r = raw[raw["ROOT"] == root]
    days = trading_days(r, ranks=(1, 2))
    r = r[r["GEN_RANK"].isin(ranks) & r["DATE"].isin(days)].copy()
    parsed = [parse_ticker(t, root) for t in r["FUT_CUR_GEN_TICKER"]]
    r["CONTRACT"] = [c.sort_key for c in parsed]
    r["FUT_CUR_GEN_TICKER"] = [c.code for c in parsed]
    wide = r.pivot(index="DATE", columns="GEN_RANK",
                   values=FIELDS + ["FUT_CUR_GEN_TICKER", "CONTRACT"]).sort_index()
    wide = wide.rename(columns={"FUT_CUR_GEN_TICKER": "TICKER"}, level=0)
    agg = r.groupby("DATE")["FUT_AGGTE_OPEN_INT"].first().reindex(wide.index)

    report = {"root": root,
              "calendar_rows": int(raw.loc[raw.ROOT == root, "DATE"].nunique()),
              "trading_days": int(len(wide)),
              "dropped_non_trading": int(raw.loc[raw.ROOT == root, "DATE"].nunique() - len(wide)),
              "stale_on_switch": 0}

    for k in ranks:
        tick = wide[("TICKER", k)].values
        switch_idx = [i for i in range(1, len(tick)) if tick[i] != tick[i - 1]]
        for f in ("PX_VOLUME", "OPEN_INT"):
            vals = pd.to_numeric(wide[(f, k)], errors="coerce").to_numpy(dtype=float, copy=True)
            for i in switch_idx:
                last = vals[i - 1]
                j = i
                while j < len(vals) and tick[j] == tick[i] and (vals[j] == last or np.isnan(vals[j])):
                    if vals[j] == last:
                        vals[j] = np.nan
                        report["stale_on_switch"] += 1
                    j += 1
            wide[(f, k)] = vals

    for f in FIELDS:
        for k in ranks:
            wide[(f, k)] = pd.to_numeric(wide[(f, k)], errors="coerce")
    wide[("AGG_OI", 0)] = agg.astype(float)
    o1, o2, ag = wide[("OPEN_INT", 1)], wide[("OPEN_INT", 2)], wide[("AGG_OI", 0)]
    bad = (o1.fillna(0) + o2.fillna(0) > 1.005 * ag) & o1.eq(o1.shift()) \
        & wide[("TICKER", 1)].eq(wide[("TICKER", 1)].shift())
    report["stale_front_oi_last_day"] = int(bad.sum())
    wide.loc[bad, ("OPEN_INT", 1)] = np.nan
    report["missing_px_last"] = int(sum(wide[("PX_LAST", k)].isna().sum() for k in ranks))
    # per-contract OI of the first two generics cannot exceed the whole-curve aggregate
    s12 = wide[("OPEN_INT", 1)].fillna(0) + wide[("OPEN_INT", 2)].fillna(0)
    report["oi_sum_exceeds_agg_after_cleaning"] = int((s12 > 1.005 * wide[("AGG_OI", 0)]).sum())
    return wide, report


def contract_panel(wide: pd.DataFrame, ranks=(1, 2)) -> dict[str, pd.DataFrame]:
    out = {}
    for f in FIELDS:
        frames = []
        for k in ranks:
            s = pd.DataFrame({"DATE": wide.index, "TICKER": wide[("TICKER", k)].values,
                              "RANK": k, "VAL": wide[(f, k)].values})
            frames.append(s)
        long = pd.concat(frames).dropna(subset=["TICKER"])
        long = long.sort_values("RANK").drop_duplicates(["DATE", "TICKER"], keep="first")
        out[f] = long.pivot(index="DATE", columns="TICKER", values="VAL").sort_index()
    return out
