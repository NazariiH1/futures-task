# Continuous futures & roll handling: write-up

**Primary:** TY (US 10y note, CBOT). **Second:** RX (Euro-Bund, Eurex), run with exactly the same settings. Every number below comes from `python run_all.py`.

## 1. Roll definition and trade-offs

All the logic works on real contracts (e.g. TYU20, TYZ20), not on generic labels like TY1. A generic is only a pointer; the positions live in the contracts. For each pair front F → next N, let `s_t = OI_N / (OI_F + OI_N)` be the share of open interest already in the next contract.

* **S (roll start):** first day `s ≥ 10%`
* **C (OI crossover):** first day `s ≥ 50%`
* **E (roll end):** first day `s ≥ 90%`; if that never happens, the front's last trading day
* **P (price roll):** `C + 1` trading day. OI for day t is only published on t+1, so P is the first day a live system can know that C happened. Backstop: if C comes too late, P is the front's last trading day.

**Testable checks:**
* C happens before the backstop
* `s` never drops back below 40% after C
* E is reached
* next-contract volume at P is at least 50% of the front's
* S→E takes no more than 10 days

TY passes all checks in 27 of 27 cycles.

**Why OI crossover:**
* **OI vs volume.** OI is the stock of positions, so its migration *is* the roll. Volume is worse: rolls trade as calendar spreads, which put the same volume on both contracts. Volume crosses over a median of 2 days *after* C.
* **OI vs calendar/FND.** A calendar or first-notice rule is known in advance, but it needs per-exchange contract specs. In TY, C comes a median of 4 trading days before FND (first notice day). In RX, C comes 4 days before expiry. One calendar offset cannot fit both.

**Gap vs `FUT_CUR_GEN_TICKER` (1.2).** Bloomberg switches generics at expiry, not when the market rolls.
* In TY the switch (G) comes a median of **19 trading days after C**. For about 30% of each quarter, TY1 quotes a delivery-month contract holding a few % of OI or less, and the generic's OI collapses.
* In RX the gap is about 4 days. Eurex has no first-notice period, so the Bund rolls in the week before the 10th-of-month delivery.

## 2. Continuous price (1.3)

Each daily change is measured within one contract: the contract held at t−1 earns its own move, and the switch happens at the close of P. **Additive (Panama) back-adjustment** is anchored at the latest price:

* **Preserves exactly:** daily point changes, i.e. P&L per contract.
* **Distorts levels:** past prices are shifted by the sum of later roll gaps. Max level error is 3.2% in TY and 7.0% in RX.
* **Distorts % returns** (because the levels moved): by up to 6 bp/day in TY and 11.5 bp/day in RX.
* A ratio adjustment would do the opposite: exact % returns, distorted point changes.

The raw generic distorts both: it puts a fake jump of up to 122 bp (TY) or 275 bp (RX) on every switch day.

## 3. Continuous OI / positioning (1.4)

* **`gen1_oi`:** collapses from ~100% to ~0 of OI every quarter. This is pure mechanics.
* **`total_oi` = OI(front) + OI(next), summed by contract.** Migration from front to next cancels exactly. One artefact remains: a temporary hump during the roll. Dealers who intermediate calendar spreads hold both legs for a while, which adds OI to both contracts. The hump is +2–3% in TY and up to +45% in RX (Sep 2026: 1.81M → 2.63M → 1.65M).
* **`roll_neutral` (final series):** inside the roll zone `[S−1, E+2] ∪ [G−1, G+1]`, daily changes are set to zero. The net change across the zone is booked on the first day after it. This needs no future data, and only positions that were closed rather than rolled show up as a change.

## 4. Robustness metric (1.5)

* **RCR (Roll Contamination Ratio).** Mean |z| of daily changes on roll days divided by mean |z| on other days. z uses a causal, robust volatility estimate. RCR ≈ 1 means the roll adds nothing. The p-value comes from randomly shifting the roll-day mask.
  * For prices, the roll days are the contract-switch days. The benchmark is the true held-contract return, because real news (e.g. central-bank meetings) also falls near quarterly expiries.
  * For `roll_neutral`, frozen days are excluded and a release covering L days is divided by √L. That way the series can't score well just by switching itself off.
* **SFAR (Signal False-Alarm Ratio).** A positioning signal fires when the z-scored 20-day change in OI exceeds 2 in absolute value. SFAR is the firing rate near rolls divided by the firing rate elsewhere.

| | price RCR: raw gen1 / Panama / true | OI RCR: gen1 / total / roll-neutral | SFAR: total / roll-neutral |
|---|---|---|---|
| TY | 1.46 / **1.18** / 1.18 | 15.6 / 2.55 / **1.72** | 3.1 / **0.98** |
| RX | 2.59 / **1.30** / 1.31 | 68.8 / 3.43 / **2.59** | 15.0 / **6.1** |

* **Prices:** the Panama series matches the true held-contract returns exactly, so it injects nothing.
* **OI:** the roll-neutral series removes most of the artefact. On TY, signals near rolls are no more frequent than elsewhere.
* **What is left on RX is real, not mechanical.** Total Bund OI falls by a median of ~8% at each roll, as some holders deliver instead of rolling. That drop is booked in one step.

## 5. Second future (1.6)

The definition holds on RX with no changes: 26 of 27 cycles pass every check. Only the *timing* differs (C is 4 days before expiry vs 19 in TY), and the OI rule finds that on its own. The one failure is RXU26: 11% of OI was held into delivery, so `s` never reached 90%. The end threshold is fragile wherever basis traders deliver. The metric is weaker on RX for the reason in §4: the predictable drop in OI at the roll. The fix is to book only the drop *in excess of* its historical median.

## 6. Part 2: STIRs (reasoning only)

Front-vs-next does not make sense for STIRs.

* **OI is spread along the strip.** Each SOFR, Euribor or SONIA contract is a *different* 3-month forward rate, and OI is spread over 10–20 of them. The front holds only a small share; the largest contract is usually the 2nd or 3rd.
* **The front is not where the risk is.** A SOFR or SONIA front inside its reference period is mostly already fixed and trades little.
* **Positions expire, they don't roll.** STIRs are cash-settled, so whole-curve OI drops at each expiry. Moving from Z to H changes your exposure; it is not the same risk under a new label.

**What survives from Part 1:** contract-level bookkeeping, measuring changes within one contract, the data cleaning, no look-ahead, and the RCR/SFAR tests.

**What changes:**
* **Prices:** use constant-maturity rates at fixed horizons (3m, 1y, 2y forward), interpolated between the two contracts around each horizon. Weights are set at t−1 so the series never jumps. Optionally use whites/reds/greens packs.
* **Positioning:** OI by maturity bucket, built from within-contract OI changes weighted by a smooth function of time to expiry, with expiry-day disappearances excluded. Every SFR contract has the same DV01, so OI is already in risk units.
* **Caveat:** much STIR OI sits in packs and curve spreads, so gross OI overstates direction.

## 7. Fragility, production monitoring, next steps

**Where it is fragile:**
* the 90% end threshold for contracts that are heavily delivered
* the assumption that OI is published on T+1
* stale Bloomberg values (see cleaning in the README)
* the frozen window hides information during the roll itself

**Production monitoring:** alert when a per-cycle check fails, when OI1 + OI2 exceeds the aggregate OI, when S→E is more than twice its median, and when RCR/SFAR drifts upward.

**With unlimited time:**
* per-contract OI from the exchanges, with publication timestamps
* book only the excess of the roll-time OI drop over its historical norm
* model dealer spread inventory explicitly instead of freezing the window
* validate against CFTC COT data and forward returns

**References:**
* Hong & Yogo (2012), JFE
* Bessembinder & Seguin (1993), JFQA
* CME Treasury futures contract specs
* Eurex Euro-Bund contract specs
* Bloomberg generic-ticker roll conventions
