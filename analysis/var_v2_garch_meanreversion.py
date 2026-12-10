"""Version 2 of the VaR regime-change analysis.

Adds the two model classes the RMM referee asked for and a larger sample:
  A) Crisis sample of the working paper (PUN, PSV, TTF; trading days 2021-2022, OOS Aug 2021-Dec 2022):
     - GARCH(1,1) with Student-t errors, parameters estimated pre-crisis and kept fixed (strict OOS),
       conditional variance updated daily;
     - GARCH(1,1)-t re-estimated every day on all data available up to t-1 (expanding window);
     - mean-reverting log-price model (discrete Ornstein-Uhlenbeck / AR(1) on log prices), pre-crisis calibration.
  B) Extended GME sample (PUN, PSV, calendar days Jan 2021 - Nov 2026), rolling 250-day estimation,
     backtest Jan 2023 - Nov 2026 (about 1,430 days): HS, EWMA, GARCH-t (refit every 20 days), AR(1)-OU.
One-day 99% VaR on log returns, long position (loss = price fall), as in the working paper,
plus the buyer's view (loss = price rise) in part B.
"""
import json, math, warnings
import numpy as np, pandas as pd
from scipy import stats
from arch import arch_model

warnings.filterwarnings("ignore")
Z99 = stats.norm.ppf(0.99)


def kupiec(x, n, p=0.01):
    ph = x / n
    if x == 0:
        lr = -2 * n * math.log(1 - p)
    else:
        lr = -2 * ((n - x) * math.log(1 - p) + x * math.log(p) - (n - x) * math.log(1 - ph) - x * math.log(ph))
    return lr, 1 - stats.chi2.cdf(lr, 1)


def christoffersen_ind(h):
    h = np.asarray(h).astype(int)
    a, b = h[:-1], h[1:]
    n00 = ((a == 0) & (b == 0)).sum(); n01 = ((a == 0) & (b == 1)).sum()
    n10 = ((a == 1) & (b == 0)).sum(); n11 = ((a == 1) & (b == 1)).sum()
    def ll(p, x0, x1):
        return (x0 * math.log(1 - p) if x0 else 0) + (x1 * math.log(p) if x1 and p > 0 else 0)
    pi0 = n01 / (n00 + n01) if n00 + n01 else 0
    pi1 = n11 / (n10 + n11) if n10 + n11 else 0
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)
    lr = -2 * (ll(pi, n00 + n10, n01 + n11) - ll(pi0, n00, n01) - ll(pi1, n10, n11))
    return lr, 1 - stats.chi2.cdf(lr, 1)


def summarise(loss, var):
    """loss and var aligned Series (positive numbers = losses)."""
    hits = (loss > var).astype(int)
    x, n = int(hits.sum()), len(hits)
    lr, p = kupiec(x, n)
    lri, pi = christoffersen_ind(hits.values)
    exc = (loss[hits == 1] / var[hits == 1])
    return dict(n=n, breaches=x, rate=x / n, kupiec_p=p, ind_p=pi, cc_p=1 - stats.chi2.cdf(lr + lri, 2),
                mean_exceed_ratio=float(exc.mean()) if x else None, avg_var=float(var.mean()))


def garch_t_params(r):
    am = arch_model(r * 100, mean="Constant", vol="GARCH", p=1, q=1, dist="t", rescale=False)
    res = am.fit(disp="off", options={"maxiter": 500})
    return res.params


def garch_t_var_path(r, params, start_idx):
    """Fixed params; filter conditional variance through the whole series; VaR_t uses info to t-1."""
    mu, om, al, be, nu = params["mu"], params["omega"], params["alpha[1]"], params["beta[1]"], params["nu"]
    x = r.values * 100
    s2 = np.empty(len(x)); s2[0] = x[:start_idx].var()
    for t in range(1, len(x)):
        s2[t] = om + al * (x[t - 1] - mu) ** 2 + be * s2[t - 1]
    q = stats.t.ppf(0.01, nu) * math.sqrt((nu - 2) / nu)
    var = -(mu + q * np.sqrt(s2)) / 100  # loss quantile for a long position
    return pd.Series(var, index=r.index)


def garch_t_quantiles(params, nu):
    return stats.t.ppf(0.01, nu) * math.sqrt((nu - 2) / nu)


def ou_params(logp):
    y, x = logp.values[1:], logp.values[:-1]
    b, a = np.polyfit(x, y, 1)
    e = y - (a + b * x)
    return a, b, e.std(ddof=2)


def ou_var_long(logp, a, b, s):
    """1-day log-return quantile under x_{t+1} = a + b x_t + e: r = a + (b-1) x_t + e."""
    mean_r = a + (b - 1) * logp.shift(1)
    return -(mean_r - Z99 * s)


def ou_var_short(logp, a, b, s):
    mean_r = a + (b - 1) * logp.shift(1)
    return mean_r + Z99 * s


# ---------------- Part A: crisis sample ----------------
def part_a():
    px = pd.read_csv("prices_2021_2022.csv", parse_dates=["date"]).set_index("date")
    r = np.log(px / px.shift(1)).dropna()
    oos0 = r.index.get_loc(r.loc["2021-08-02":].index[0])
    out = {}
    for s in ["PUN", "TTF", "PSV"]:
        rs = r[s]; loss = -rs.iloc[oos0:]
        pre = rs.iloc[:oos0]
        d = {}
        # GARCH fixed pre-crisis params
        prm = garch_t_params(pre)
        d["garch_params_pre"] = {k: float(v) for k, v in prm.items()}
        v_fix = garch_t_var_path(rs, prm, oos0).iloc[oos0:]
        d["GARCH-t fixed"] = summarise(loss, v_fix)
        # GARCH re-estimated daily (expanding)
        vs = []
        for t in range(oos0, len(rs)):
            hist = rs.iloc[:t]
            am = arch_model(hist * 100, mean="Constant", vol="GARCH", p=1, q=1, dist="t", rescale=False)
            res = am.fit(disp="off", options={"maxiter": 300})
            f = res.forecast(horizon=1, reindex=False)
            sig = math.sqrt(f.variance.values[-1, 0]); nu = res.params["nu"]
            q = stats.t.ppf(0.01, nu) * math.sqrt((nu - 2) / nu)
            vs.append(-(res.params["mu"] + q * sig) / 100)
        d["GARCH-t re-estimated"] = summarise(loss, pd.Series(vs, index=loss.index))
        # OU on log prices, pre-crisis calibration
        lp = np.log(px[s])
        a, b, sd = ou_params(lp.iloc[:oos0 + 1])
        d["ou_params_pre"] = dict(a=a, b=b, sigma=sd, half_life_days=math.log(0.5) / math.log(b) if 0 < b < 1 else None)
        v_ou = ou_var_long(lp, a, b, sd).loc[loss.index]
        d["OU (mean-reverting) MC"] = summarise(loss, v_ou)
        # EWMA reference
        ew = np.sqrt(rs.pow(2).ewm(alpha=0.06, adjust=False).mean().shift(1)) * Z99
        d["EWMA"] = summarise(loss, ew.loc[loss.index])
        out[s] = d
    return out


# ---------------- Part B: extended GME sample ----------------
def part_b():
    df = pd.read_csv("gme_daily_2021_2026.csv", parse_dates=["date"]).set_index("date")
    out = {}
    W = 250
    for s in ["PUN", "PSV"]:
        lp = np.log(df[s]); r = lp.diff().dropna()
        test_idx = r.loc["2023-01-01":].index
        res_long, res_short = {}, {}
        # HS rolling
        hs_l = (-r).rolling(W).quantile(0.99).shift(1)
        hs_s = r.rolling(W).quantile(0.99).shift(1)
        # EWMA
        sig = np.sqrt(r.pow(2).ewm(alpha=0.06, adjust=False).mean().shift(1))
        # GARCH-t rolling, refit every 20 days, variance filtered daily
        gl, gs = pd.Series(index=test_idx, dtype=float), pd.Series(index=test_idx, dtype=float)
        pos = [r.index.get_loc(t) for t in test_idx]
        prm = None
        for k, i in enumerate(pos):
            if k % 20 == 0:
                prm = garch_t_params(r.iloc[i - W:i])
                mu, om, al, be, nu = prm["mu"], prm["omega"], prm["alpha[1]"], prm["beta[1]"], prm["nu"]
                x = r.iloc[i - W:i].values * 100
                s2 = x.var()
                for xx in x:
                    s2 = om + al * (xx - mu) ** 2 + be * s2
                qn = stats.t.ppf(0.01, nu) * math.sqrt((nu - 2) / nu)
            else:
                xx = r.iloc[i - 1] * 100
                s2 = om + al * (xx - mu) ** 2 + be * s2
            sd = math.sqrt(s2)
            gl.iloc[k] = -(mu + qn * sd) / 100
            gs.iloc[k] = (mu - qn * sd) / 100
        # OU rolling (re-estimated daily on 250 obs window of log prices)
        ou_l, ou_s = pd.Series(index=test_idx, dtype=float), pd.Series(index=test_idx, dtype=float)
        for k, i in enumerate(pos):
            j = lp.index.get_loc(r.index[i])
            a, b, sd_ = ou_params(lp.iloc[j - W:j])
            m = a + (b - 1) * lp.iloc[j - 1]
            ou_l.iloc[k] = -(m - Z99 * sd_); ou_s.iloc[k] = m + Z99 * sd_
        L, S = -r.loc[test_idx], r.loc[test_idx]
        for name, vl, vs in [("Historical 250d", hs_l, hs_s), ("EWMA", sig * Z99, sig * Z99),
                             ("GARCH-t", gl, gs), ("OU (mean-reverting)", ou_l, ou_s)]:
            res_long[name] = summarise(L, vl.loc[test_idx])
            res_short[name] = summarise(S, vs.loc[test_idx])
        # by year breach counts for GARCH and HS, buyer's view
        byyear = {}
        for name, vs in [("Historical 250d", hs_s), ("GARCH-t", gs), ("EWMA", sig * Z99)]:
            h = (S > vs.loc[test_idx]).astype(int)
            byyear[name] = {str(y): int(v) for y, v in h.groupby(h.index.year).sum().items()}
        out[s] = dict(n_test=len(test_idx), test_start=str(test_idx[0].date()), test_end=str(test_idx[-1].date()),
                      long=res_long, short_buyer=res_short, breaches_by_year_buyer=byyear)
    return out


if __name__ == "__main__":
    res = {"A_crisis_sample": part_a(), "B_extended_gme": part_b()}
    json.dump(res, open("results_v2.json", "w"), indent=1, default=float)
    for part, d in res.items():
        print("=====", part)
        for s, v in d.items():
            print("--", s)
            for k, m in v.items():
                if isinstance(m, dict) and "breaches" in m:
                    print(f"  {k:24s} {m['breaches']:4d}/{m['n']} {m['rate']:.2%}  kupiec p={m['kupiec_p']:.3f} ind p={m['ind_p']:.3f}")
                elif k in ("long", "short_buyer"):
                    print("  [", k, "]")
                    for kk, mm in m.items():
                        print(f"    {kk:24s} {mm['breaches']:4d}/{mm['n']} {mm['rate']:.2%}  kupiec p={mm['kupiec_p']:.3f} ind p={mm['ind_p']:.3f} avgVaR={mm['avg_var']:.2%}")
                elif k in ("ou_params_pre", "garch_params_pre", "breaches_by_year_buyer"):
                    print("  ", k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in m.items()})
