import pandas as pd, numpy as np

p = "data/4_stock_return_value.xlsx"
df = pd.read_excel(p)
df["证券代码"] = df["证券代码"].astype(str).str.zfill(6)
for c in ["月个股流通市值", "月个股总市值", "回报率"]:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
df["交易月份"] = df["交易月份"].astype(int)

def make_full(df):
    out = []
    for code, g in df.groupby("证券代码", sort=True):
        lo, hi = g["交易月份"].min(), g["交易月份"].max()
        i0 = (lo // 100 - 1) * 12 + lo % 100 - 1
        i1 = (hi // 100 - 1) * 12 + hi % 100
        ms = [((i // 12) + 1) * 100 + (i % 12) + 1 for i in range(i0, i1 + 1)]
        gg = g.set_index("交易月份").reindex(ms)
        gg["证券代码"] = code
        gg.index.name = "交易月份"
        out.append(gg.reset_index())
    full = pd.concat(out, ignore_index=True)
    full = full.sort_values(["证券代码", "交易月份"]).reset_index(drop=True)
    for c in ["月个股流通市值", "月个股总市值", "回报率"]:
        full[c] = full.groupby("证券代码")[c].ffill()
    return full

full = make_full(df)
cnt = full.groupby("证券代码")["回报率"].apply(lambda s: s.notna().sum())
sr = full[full["证券代码"].isin(cnt[cnt >= 36].index)].sort_values(["证券代码", "交易月份"]).reset_index(drop=True)

def stage(s, a, b):
    w = b - a + 1
    return s.rolling(w, min_periods=w).apply(lambda x: np.prod(1 + x) - 1, raw=True).shift(-b)

NAMES = {"R(-3,-1)": (-3, -1), "R(-6,-1)": (-6, -1), "R(-12,-7)": (-12, -7), "R(-36,-25)": (-36, -25)}
for nm, (a, b) in NAMES.items():
    sr[nm] = sr.groupby("证券代码")["回报率"].transform(lambda s: stage(s, a, b))

# check missing-window logic: R(-3,-1) should be NaN if any of t-3..t-1 missing
sub = sr[sr["证券代码"] == "000001"].reset_index(drop=True)
print(sub.loc[20:30, ["交易月份", "回报率", "R(-3,-1)"]])
# find a NaN return row
nanpos = sub.index[sub["回报率"].isna()].tolist()
print("nan rows", nanpos[:5])
for i in nanpos[:2]:
    print(sub.loc[max(0, i - 1):i + 4, ["交易月份", "回报率", "R(-3,-1)", "R(-6,-1)"]])

# --- Q3: groups
def hl_for(nm):
    d = sr[["交易月份", "证券代码", "回报率", nm]].dropna().copy()
    rows = []
    for m, g in d.groupby("交易月份"):
        q25, q75 = g[nm].quantile(0.25), g[nm].quantile(0.75)
        lo = g[g[nm] <= q25]["回报率"].mean()
        hi = g[g[nm] > q75]["回报率"].mean()
        rows.append((m, len(g), lo, hi, (hi - lo) if (not np.isnan(lo) and not np.isnan(hi)) else np.nan))
    r = pd.DataFrame(rows, columns=["交易月份", "n", "lo", "hi", "hl"]).set_index("交易月份")
    return r

hl = {}
for nm in NAMES:
    r = hl_for(nm)
    print(nm, "months", len(r), r.index.min(), r.index.max(), "n range", r["n"].min(), r["n"].max(), "hl nan", r["hl"].isna().sum())
    print(r["hl"].describe())
    hl[nm] = r["hl"]

hl_ports_df = pd.DataFrame({f"{nm} H-L": hl[nm] for nm in NAMES}).sort_index()
print(hl_ports_df.info())
print(hl_ports_df.describe())

cum = {}
for c in hl_ports_df.columns:
    s = hl_ports_df[c]
    valid = s.dropna()
    cum[c] = np.prod(1 + valid) - 1
print("final cum returns:", cum)
for c in hl_ports_df.columns:
    s = hl_ports_df[c].dropna()
    print(c, "first", s.index.min(), "last", s.index.max(), "n", len(s), "final", np.prod(1 + s) - 1)
