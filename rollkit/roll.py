"""Roll definition (OI crossover), evaluated per cycle front F -> next N on real contracts.

    s_t = OI_N / (OI_F + OI_N)
    S = first day s >= 10%     roll start
    C = first day s >= 50%     OI crossover
    E = first day s >= 90%     roll end (fallback: front's last trading day)
    P = C + 1 trading day      price roll (OI for day t is published on t+1)
    Backstop: if C is not reached in time, P = front's last trading day.

For comparison (Part 1.1/1.2) each cycle also gets the volume crossover V, the CBOT
first-notice day FND (Treasuries only) and the Bloomberg generic switch G.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import parse_ticker

CBOT_TREASURIES = {"TY", "FV", "TU", "US", "WN"}


@dataclass(frozen=True)
class RollConfig:
    start_thr: float = 0.10
    cross_thr: float = 0.50
    end_thr: float = 0.90
    exec_lag: int = 1      # trading days between C and P
    post_buffer: int = 2   # days after E still treated as roll-affected


def _first(s: pd.Series, thr: float):
    hit = s[s >= thr]
    return hit.index[0] if len(hit) else pd.NaT


def first_notice_day(contract: str, root: str, days: pd.DatetimeIndex):
    """CBOT Treasury FND: last business day of the month before the delivery month."""
    if root not in CBOT_TREASURIES:
        return pd.NaT
    c = parse_ticker(contract, root)
    m0 = pd.Timestamp(year=c.year, month=c.month, day=1)
    prior = days[(days < m0) & (days >= m0 - pd.offsets.MonthBegin(1))]
    return prior[-1] if len(prior) else pd.NaT


def detect_rolls(wide: pd.DataFrame, cp: dict, root: str, cfg: RollConfig = RollConfig()) -> pd.DataFrame:
    days = wide.index
    pos = pd.Series(np.arange(len(days)), index=days)
    gen1 = wide[("TICKER", 1)]
    switches = gen1[gen1.ne(gen1.shift())].index[1:]
    oi, vol = cp["OPEN_INT"], cp["PX_VOLUME"]

    def gap(a, b):
        return int(pos[b] - pos[a]) if pd.notna(a) and pd.notna(b) else np.nan

    rows, prev = [], days[0]
    for G in switches:
        F, N = gen1.loc[:G].iloc[-2], gen1.loc[G]
        W = days[(days >= prev) & (days < G)]
        prev = G
        s = (oi.loc[W, N] / (oi.loc[W, F] + oi.loc[W, N])).dropna()
        if s.empty or s.iloc[0] >= cfg.start_thr:  # roll began before the sample
            continue
        S, C, E = _first(s, cfg.start_thr), _first(s, cfg.cross_thr), _first(s, cfg.end_thr)
        last = W[-1]
        end_not_reached = pd.isna(E)
        if end_not_reached:
            E = last
        backstop = pd.isna(C) or pos[C] + cfg.exec_lag > pos[last]
        P = last if backstop else days[pos[C] + cfg.exec_lag]
        dv = (vol.loc[W, N] - vol.loc[W, F]).dropna()
        V = dv[dv > 0].index[0] if (dv > 0).any() else pd.NaT
        reversal = bool(pd.notna(C) and (s.loc[C:] < cfg.cross_thr - 0.10).any())
        fnd = first_notice_day(F, root, days)
        rows.append(dict(
            front=F, next=N, S=S, C=C, E=E, P=P, V=V, FND=fnd, G=G,
            S_to_E=gap(S, E), C_to_G=gap(C, G), C_to_V=gap(C, V), C_to_FND=gap(C, fnd),
            backstop=backstop, oi_reversal=reversal, end_not_reached=end_not_reached,
            next_to_front_vol_at_P=vol.at[P, N] / vol.at[P, F],
        ))
    return pd.DataFrame(rows)


def held_contract(rolls: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """Contract held at the close of each day: switch F -> N at the close of P."""
    held = pd.Series(rolls.iloc[0]["front"], index=days, dtype=object)
    for _, r in rolls.iterrows():
        held[days > r["P"]] = r["next"]
    return held


def roll_zones(rolls: pd.DataFrame, days: pd.DatetimeIndex, cfg: RollConfig = RollConfig()) -> pd.Series:
    """Roll-affected days: [S-1, E+buffer] (migration) and [G-1, G+1] (expiry)."""
    pos = pd.Series(np.arange(len(days)), index=days)
    z = pd.Series(False, index=days)
    for _, r in rolls.iterrows():
        a = max(pos[r["S"]] - 1, 0)
        b = min(max(pos[r["E"]] + cfg.post_buffer, pos[r["P"]] + 1), len(days) - 1)
        z.iloc[a:b + 1] = True
        g = pos[r["G"]]
        z.iloc[max(g - 1, 0):min(g + 1, len(days) - 1) + 1] = True
    return z


def switch_days(rolls: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """Days on which a price series changes contract: P+1 (ours) and G (Bloomberg)."""
    m = pd.Series(False, index=days)
    for _, r in rolls.iterrows():
        i = days.get_loc(r["P"]) + 1
        if i < len(days):
            m.iloc[i] = True
        m.loc[r["G"]] = True
    return m
