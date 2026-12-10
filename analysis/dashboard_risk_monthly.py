"""Monthly risk series for the dashboard: rolling 250-day GARCH(1,1)-t one-day 99% VaR (both tails) for PUN and PSV."""
import json, math, warnings
import numpy as np, pandas as pd
from scipy import stats
from arch import arch_model
warnings.filterwarnings("ignore")
df = pd.read_csv("gme_daily_2021_2026.csv", parse_dates=["date"]).set_index("date")
W = 250
out = {}
for s in ["PUN", "PSV"]:
    r = np.log(df[s]).diff().dropna()
    up = pd.Series(index=r.index[W:], dtype=float); dn = up.copy()
    for k, i in enumerate(range(W, len(r))):
        if k % 20 == 0:
            res = arch_model(r.iloc[i - W:i] * 100, mean="Constant", vol="GARCH", p=1, q=1, dist="t", rescale=False).fit(disp="off")
            mu, om, al, be, nu = res.params[["mu", "omega", "alpha[1]", "beta[1]", "nu"]]
            s2 = float(np.var(r.iloc[i - W:i].values * 100))
            for xx in r.iloc[i - W:i].values * 100:
                s2 = om + al * (xx - mu) ** 2 + be * s2
            qn = stats.t.ppf(0.99, nu) * math.sqrt((nu - 2) / nu)
        else:
            xx = r.iloc[i - 1] * 100
            s2 = om + al * (xx - mu) ** 2 + be * s2
        sd = math.sqrt(s2)
        up.iloc[k] = (mu + qn * sd) / 100
        dn.iloc[k] = (-mu + qn * sd) / 100
    # convert log quantiles to simple % change (more readable): exp(q)-1
    upp, dnp = np.expm1(up), -np.expm1(-dn)
    rr = np.expm1(r.loc[up.index])
    m = pd.DataFrame({"var_up": upp, "var_dn": dnp, "ret": rr, "br_up": (r.loc[up.index] > up).astype(int),
                      "br_dn": (-r.loc[up.index] > dn).astype(int)})
    g = m.groupby(m.index.to_period("M"))
    mm = pd.DataFrame({"var_up": g.var_up.mean(), "var_dn": g.var_dn.mean(), "max_up": g.ret.max(), "max_dn": -g.ret.min(),
                       "br_up": g.br_up.sum(), "br_dn": g.br_dn.sum(), "days": g.ret.count()})
    mm = mm[mm.index >= pd.Period("2022-01", "M")]
    out[s] = [dict(m=str(p), vu=round(v.var_up * 100, 1), vd=round(v.var_dn * 100, 1), mu=round(v.max_up * 100, 1),
                   md=round(v.max_dn * 100, 1), bu=int(v.br_up), bd=int(v.br_dn)) for p, v in mm.iterrows()]
    print(s, len(out[s]), out[s][-1], "tot br 2023+:", int(m.loc["2023":].br_up.sum()), int(m.loc["2023":].br_dn.sum()), len(m.loc["2023":]))
json.dump(out, open("risk_monthly.json", "w"))
