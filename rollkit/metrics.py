"""Roll-robustness metrics.

RCR (Roll Contamination Ratio) = mean |z| of daily changes on roll days / mean |z| on other
days, z = change / causal robust vol (1.4826 x 60d MAD of non-roll days, lagged 1 day).
RCR ~ 1: the roll injects nothing. p-value: circularly shift the roll-day mask at random.
For the frozen OI series, frozen days are excluded and a release booking L days of change is
scaled by 1/sqrt(L), so the series cannot score well simply by switching itself off.

SFAR (Signal False-Alarm Ratio): a positioning signal (z-scored 20d log change of OI) fires
at |z| > 2. SFAR = P(fire | window overlaps a roll) / P(fire | it does not). ~1 = clean.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def robust_z(x: pd.Series, zone: pd.Series, window: int = 60) -> pd.Series:
    clean = x.where(~zone)
    med = clean.rolling(window, min_periods=20).median()
    mad = (clean - med).abs().rolling(window, min_periods=20).median()
    sigma = (1.4826 * mad).shift(1)
    return x / sigma.where(sigma > 0)


def _rcr(absz, m):
    a, b = absz[m], absz[~m]
    return np.nanmean(a) / np.nanmean(b)


def rcr(x: pd.Series, zone: pd.Series, accum: pd.Series | None = None,
        n_perm: int = 2000, seed: int = 0) -> dict:
    if accum is not None:
        x = x / np.sqrt(accum.where(accum > 0))
    absz = robust_z(x, zone).abs().values
    m = zone.values.astype(bool)
    obs = _rcr(absz, m)
    shifts = np.random.default_rng(seed).integers(5, len(m) - 5, size=n_perm)
    perm = np.array([_rcr(absz, np.roll(m, k)) for k in shifts])
    return dict(RCR=obs, p_value=(1 + np.sum(perm >= obs)) / (1 + n_perm),
                max_abs_z_roll=np.nanmax(absz[m]))


def sfar(oi: pd.Series, zone: pd.Series, horizon: int = 20, thr: float = 2.0) -> dict:
    ch = np.log(oi).diff(horizon)
    sig = (ch - ch.rolling(250, min_periods=60).mean().shift(1)) / ch.rolling(250, min_periods=60).std().shift(1)
    near = zone.astype(int).rolling(horizon + 1, min_periods=1).max().astype(bool)
    ok, fire = sig.notna(), sig.abs() > thr
    p_in, p_out = fire[near & ok].mean(), fire[~near & ok].mean()
    return dict(fire_rate_roll=p_in, fire_rate_other=p_out,
                SFAR=p_in / p_out if p_out > 0 else np.inf)
