"""Figures: one roll in detail, continuous price, continuous OI."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, GREEN, RED, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#e34948", "#52514e"
plt.rcParams.update({"axes.grid": True, "grid.color": "#e4e3df", "axes.spines.top": False,
                     "axes.spines.right": False, "font.size": 9, "legend.frameon": False})


def roll_anatomy(wide, cp, row, path):
    days = wide.index
    idx = days[max(days.get_loc(row["S"]) - 8, 0):days.get_loc(row["G"]) + 4]
    F, N = row["front"], row["next"]
    oi, vol = cp["OPEN_INT"].reindex(idx), cp["PX_VOLUME"].reindex(idx)
    fig, ax = plt.subplots(3, 1, figsize=(9, 7.5), sharex=True)
    ax[0].plot(idx, oi[F] / 1e6, color=BLUE, label=F)
    ax[0].plot(idx, oi[N] / 1e6, color=ORANGE, label=N)
    ax[0].plot(idx, wide.loc[idx, ("AGG_OI", 0)] / 1e6, color=GREY, ls="--", label="aggregate OI")
    ax[0].set_ylabel("OI, mn"); ax[0].legend(loc="center left")
    ax[1].plot(idx, vol[F] / 1e6, color=BLUE, label=F)
    ax[1].plot(idx, vol[N] / 1e6, color=ORANGE, label=N)
    ax[1].set_ylabel("volume, mn"); ax[1].legend(loc="upper left")
    ax[2].plot(idx, oi[N] / (oi[F] + oi[N]), color=GREEN, marker="o", ms=3)
    ax[2].set_ylabel("next-contract OI share"); ax[2].set_ylim(-0.02, 1.02)
    for k in ["S", "C", "E", "P", "V", "FND", "G"]:
        d = row.get(k)
        if d is not None and d == d and d in idx:
            for a in ax:
                a.axvline(d, color=RED if k == "P" else GREY, lw=0.8, ls="-" if k == "P" else ":")
            ax[2].text(d, 0.35, f" {k}", rotation=90, ha="right", fontsize=8, color=GREY,
                       transform=ax[2].get_xaxis_transform())
    fig.suptitle(f"Roll {F} -> {N}  (G = Bloomberg generic switch, V = volume crossover)")
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)


def continuous_price(px, root, path):
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(px.index, px["raw_gen1"], color=GREY, lw=1, label="raw 1st generic")
    ax.plot(px.index, px["panama"], color=BLUE, label="additive (Panama) back-adjusted")
    ax.set_title(f"{root}: continuous price"); ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)


def continuous_oi(oi, root, path):
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(oi.index, oi["gen1_oi"] / 1e6, color=GREY, lw=0.8, label="1st generic OI (naive)")
    ax.plot(oi.index, oi["total_oi"] / 1e6, color=BLUE, lw=1, label="front + next OI")
    ax.plot(oi.index, oi["roll_neutral"] / 1e6, color=ORANGE, lw=1.4, label="roll-neutral OI")
    ax.set_ylabel("mn contracts"); ax.set_title(f"{root}: continuous open interest"); ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)
