# Continuous Futures & Roll Handling

Run the code:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python run_all.py FUT_raw_data.csv
.venv/bin/python -m pytest -q tests
```

This runs Part 1 on TY (primary) and RX (second future). It prints the results and writes the tables and figures to `outputs/<ROOT>/`. The write-up is in [WRITEUP.md](WRITEUP.md).

## Code

* `rollkit/data.py`: loading and cleaning the data; re-keying it by real contract
* `rollkit/roll.py`: roll definition, plus volume-crossover, FND and Bloomberg switch dates for comparison
* `rollkit/prices.py`: continuous price (additive back-adjustment)
* `rollkit/positioning.py`: continuous OI (`total_oi`, `roll_neutral`)
* `rollkit/metrics.py`: robustness metrics (RCR, SFAR)
* `rollkit/plots.py`: figures
* `tests/`: one test file per module, synthetic data in `conftest.py`; tests on synthetic data where the right answer is known (cleaning, roll dates, backstop, FND, no jump after back-adjustment, OI roll-invariance, metrics detect injected jumps)

## Data cleaning

1. **Tickers normalised.** Whitespace is stripped, and one- and two-digit years are treated as the same contract (`TYZ5` = `TYZ25`).
2. **Non-trading days removed, per root.** These are weekends and forward-filled holidays, i.e. days where every field of generics 1–2 is unchanged from the previous row. Done per root because CME and Eurex have different holidays.
3. **Stale values after generic switches set to NaN.** When a generic starts pointing to a contract that hasn't traded yet, Bloomberg keeps showing the previous contract's volume and OI, sometimes for weeks. Example: TY2 in June 2020 showed 3.30M lots, while OI1 + OI2 exceeded the aggregate.
4. **Stale front OI on the last trading day set to NaN.** It repeats the previous day's value, while the aggregate already excludes the expiring contract.
5. **Missing OI leg imputed.** If one leg of front + next OI is missing, it is filled as aggregate minus the other leg.
6. **3rd bond generic not used.** It trades about 1 lot a day, and its price is often a copy of generic 2.

## Assumptions

* OI for day t becomes available on t+1.
* Thresholds of 10%, 50% and 90% are the same for every contract.

## AI use

* AI tools: Claude Code was used for data exploration, drafting code and drafting the write-up. All numbers come from running the code.
