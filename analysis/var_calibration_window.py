"""How the calibration window changes a VaR estimate: calibrate on 2024-2025, backtest on 2026.

Usage: python var_calibration_window.py <dir with GME xlsx files>
Uses the hourly MGP yearly files (2023-2026) and the MGP-GAS thermal-year files, read with
monthly/monthly_report.py. Buyer's view: the risk is a price RISE, so the loss is the positive % change.
Figures quoted in the RivistaEnergia.it note (data to 30 Nov 2026).
"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "monthly"))
import monthly_report as mr  # noqa: E402

CAL = ("2024-01-01", "2025-12-31")
TEST = ("2026-01-01", "2026-11-30")


def backtest(loss, horizon_label):
    cal, test = loss[CAL[0]:CAL[1]], loss[TEST[0]:TEST[1]]
    var95 = np.percentile(cal, 95)
    es975 = cal[cal >= np.percentile(cal, 97.5)].mean()
    es_real = test[test >= np.percentile(test, 97.5)].mean()
    print(f"{horizon_label}: VaR95 {var95:.2%} | breaches {int((test > var95).sum())}/{len(test)} "
          f"({(test > var95).mean():.1%}, expected 5%) | ES97.5 calibrated {es975:.2%}, realised {es_real:.2%} "
          f"| max {test.max():.2%} on {test.idxmax().date()}")
    return var95


def main(d):
    p = pd.concat([mr.read_power(d, y) for y in (2023, 2024, 2025, 2026)])
    pun = p.groupby("date")["PUN"].mean()
    psv = mr.read_gas(d)
    for name, s in (("PSV", psv), ("PUN", pun)):
        s = s["2023-01-01":TEST[1]].dropna()
        r1 = (s / s.shift(1) - 1).dropna()  # simple % change
        print(f"\n== {name}")
        backtest(r1, "1 day")
        if name == "PSV":
            backtest((s / s.shift(20) - 1).dropna(), "20 days")
            test = r1[TEST[0]:TEST[1]]
            roll = r1.rolling(250).quantile(0.95).shift(1).loc[test.index]
            ewma = 1.645 * np.sqrt(r1.pow(2).ewm(alpha=0.06, adjust=False).mean().shift(1)).loc[test.index]
            print(f"rolling 250d breaches {int((test > roll).sum())} | EWMA(0.94) breaches {int((test > ewma).sum())}")
            print("monthly breaches (fixed window):",
                  (test > np.percentile(r1[CAL[0]:CAL[1]], 95)).groupby(test.index.to_period("M")).sum().to_dict())


if __name__ == "__main__":
    main(sys.argv[1])
