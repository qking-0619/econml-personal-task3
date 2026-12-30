import pandas as pd, numpy as np

p = "data/4_stock_return_value.xlsx"
raw = pd.read_excel(p)
print(raw.shape, raw.dtypes.to_dict())
df = raw.copy()
df["证券代码"] = df["证券代码"].astype(str).str.zfill(6)
for c in ["月个股流通市值", "月个股总市值", "回报率"]:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
df["交易月份"] = df["交易月份"].astype(int)
print(df.dtypes)
print("n stocks", df["证券代码"].nunique())
print("na", df.isna().sum().to_dict())

# continuity
def mi(m): return (m // 100 - 1) * 12 + m % 100
d = df.sort_values(["证券代码", "交易月份"]).copy()
d["_mi"] = mi(d["交易月份"])
d["_prev"] = d.groupby("证券代码")["_mi"].shift(1)
disc = d[d["_prev"].notna() & (d["_mi"] - d["_prev"] > 1)].copy()
disc["gap"] = disc["_mi"] - disc["_prev"]
print("disc count", len(disc), "stocks", disc["证券代码"].nunique())
print(disc.head(10)[["证券代码", "交易月份", "gap"]])
print("gap dist", disc["gap"].value_counts().sort_index().head(10).to_dict())

# reindex fill
out = []
for code, g in df.groupby("证券代码", sort=True):
    lo, hi = g["交易月份"].min(), g["交易月份"].max()
    idx = [(lo // 100 - 1) * 12 + lo % 100 + k for k in range((hi // 100 - 1) * 12 + hi % 100 - ((lo // 100 - 1) * 12 + lo % 100) + 1)]
    months = [(i // 12 + 1) * 100 + i % 12 + 1 for i in idx]
    gg = g.set_index("交易月份").reindex(months)
    gg["证券代码"] = code
    out.append(gg.reset_index().rename(columns={"index": "交易月份"}))
full = pd.concat(out, ignore_index=True)
full = full.sort_values(["证券代码", "交易月份"]).reset_index(drop=True)
for c in ["月个股流通市值", "月个股总市值", "回报率"]:
    full[c] = full.groupby("证券代码")[c].ffill()
print(full.shape, full.isna().sum().to_dict())
print(full.dtypes)

# screen
cnt = full.groupby("证券代码")["回报率"].apply(lambda s: s.notna().sum())
keep = cnt[cnt >= 36].index
print("keep", len(keep))
sr = full[full["证券代码"].isin(keep)].sort_values(["证券代码", "交易月份"]).reset_index(drop=True)
print(sr.shape, sr["证券代码"].nunique())

# stage returns helper per stock series indexed by month
def stage_returns(s, a, b):
    """s: Series indexed by month int, values returns. window t-a..t-b inclusive."""
    ss = s.copy()
    w = b - a + 1
    r = ss.rolling(w, min_periods=w).apply(lambda x: np.prod(1 + x) - 1, raw=True)
    # rolling window ending at t-b -> shift b periods
    return r.shift(-b)

test = sr.groupby("证券代码")["回报率"]
names = {(-3, -1): "R(-3,-1)", (-6, -1): "R(-6,-1)", (-12, -7): "R(-12,-7)", (-36, -25): "R(-36,-25)"}
cols = {}
for (a, b), nm in names.items():
    cols[nm] = sr.groupby("证券代码")["回报率"].transform(lambda s: stage_returns(s, a, b))
res = pd.concat([sr] + [cols[nm].rename(nm) for nm in cols], axis=1)
print(res.describe().T)
print(res.isna().sum())
# manual check one stock
code = "000001"
sub = sr[sr["证券代码"] == code].reset_index(drop=True)
vals = sub["回报率"].values
idx = 20
man = np.prod(1 + vals[idx - 3:idx]) - 1
print("manual R(-3,-1)", sub.loc[idx, "交易月份"], man, res.loc[(res["证券代码"] == code), "R(-3,-1)"].values[idx])
man2 = np.prod(1 + vals[idx - 36:idx - 24]) - 1
print("manual R(-36,-25)", man2, res.loc[(res["证券代码"] == code), "R(-36,-25)"].values[idx])
# window with missing: find rows where R(-3,-1) notna but any missing in window
sub = res[res["证券代码"] == code].reset_index(drop=True)
for i in range(3, len(sub)):
    win = sub["回报率"].values[i-3:i]
    if sub["R(-3,-1)"].isna().all(): break

