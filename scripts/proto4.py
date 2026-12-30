import pandas as pd, numpy as np

exec(open('scripts/proto3.py', encoding='utf-8').read().split('# --- Q3')[0])

IND = "R(-12,-7)"
MONTHS = []
for y in range(2010, 2020):
    for m in range(1, 13):
        MONTHS.append(y * 100 + m)
print(len(MONTHS), MONTHS[0], MONTHS[-1])

d = sr[["交易月份", "证券代码", "回报率", IND]].copy()
print("missing months in sr:", [m for m in MONTHS if m not in set(d["交易月份"])])

# returns pivot
ret_p = sr.pivot(index="交易月份", columns="证券代码", values="回报率").reindex(MONTHS)
ind_p = sr.pivot(index="交易月份", columns="证券代码", values=IND).reindex(MONTHS)
print("ret shape", ret_p.shape, "nan", ret_p.isna().sum().sum())

INIT = 1_000_000.0
BUY = SELL = 0.001
nav = INIT
rows = []
prev_hold = {}   # code -> weight at end of prev month (drifted to next month start)
prev_val = {}    # code -> value at end of prev month
nav_rows = []
for i, m in enumerate(MONTHS):
    r_m = ret_p.loc[m]
    ind_m = ind_p.loc[m]
    valid = ind_m.notna() & r_m.notna()
    q75 = ind_m[valid].quantile(0.75)
    sel = sorted(ind_m.index[valid & (ind_m > q75)])
    n = len(sel)
    w_target = {c: 1.0 / n for c in sel}

    # benchmark: all tradable equal weight
    bench_r = r_m[valid].mean()

    # drifted weights from previous holdings expressed at start of month m
    # prev_val: market value at end of prev month; drift = prev_val[i]*(1+r_m[i]) -> at start of month m
    drift_val = {}
    tot_drift = 0.0
    for c, v in prev_val.items():
        v2 = v * (1 + r_m.get(c, 0.0)) if pd.notna(r_m.get(c, np.nan)) else v
        drift_val[c] = v2
        tot_drift += v2
    if tot_drift > 0:
        w_drift = {c: v / tot_drift for c, v in drift_val.items()}
    else:
        w_drift = {}

    if i == 0:
        turnover = 1.0
        cost = BUY * INIT * turnover
    else:
        allc = set(w_target) | set(w_drift)
        turnover = 0.5 * sum(abs(w_target.get(c, 0.0) - w_drift.get(c, 0.0)) for c in allc)
        cost = (BUY + SELL) * turnover * nav  # nav is beginning-of-month NAV (end prev)
    gross_r = r_m[sel].mean()
    net_r = (1 + gross_r) * (1 - cost / nav) - 1
    nav_end = nav * (1 + net_r)
    bench_nav = INIT if i == 0 else rows[-1]["bench_nav"]
    bench_nav_end = bench_nav * (1 + bench_r)
    rows.append(dict(交易月份=m, n_stocks=n, gross_r=gross_r, turnover=turnover, cost=cost,
                     net_r=net_r, nav=nav_end, bench_r=bench_r, bench_nav=bench_nav_end))
    prev_val = {c: nav_end * w for c, w in w_target.items()}
    nav = nav_end

res = pd.DataFrame(rows).set_index("交易月份")
print(res.head(6))
print(res.tail(4))
print(res[["n_stocks", "gross_r", "turnover", "cost", "net_r", "nav", "bench_r", "bench_nav"]].describe())

nav_s = res["nav"]
bench_s = res["bench_nav"]
cum_ret = nav_s.iloc[-1] / INIT - 1
yrs = len(MONTHS) / 12
ann = (nav_s.iloc[-1] / INIT) ** (1 / yrs) - 1
vol = res["net_r"].std(ddof=1) * np.sqrt(12)
sharpe = ann / vol
dd = nav_s / nav_s.cummax() - 1
mdd = dd.min()
calmar = ann / abs(mdd)
win = (res["net_r"] > 0).mean()
print("NAV first", nav_s.iloc[0], "end", nav_s.iloc[-1], "cum", cum_ret, "ann", ann, "vol", vol, "sharpe", sharpe, "mdd", mdd, "calmar", calmar, "win", win)
print("bench end", bench_s.iloc[-1], "bench cum", bench_s.iloc[-1]/INIT-1)
print("avg n", res["n_stocks"].mean(), "avg turnover", res["turnover"].mean(), "total cost", res["cost"].sum())
print("first month:", res.iloc[0].to_dict())
print("last holdings", n, len(sel))
