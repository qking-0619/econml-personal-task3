import json, sys, copy
from pathlib import Path

ROOT = Path(".").resolve()
SRC = ROOT / "第三题-股票动量的简单分析.ipynb"
DST = ROOT / "第三题-股票动量的简单分析.ipynb"

nb = json.loads(SRC.read_text(encoding="utf-8"))

def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}

def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": src.strip("\n").splitlines(keepends=True)}

# ---------------- 第 1 小题 作答区 ----------------
cell_q1_answer = md(r"""
### 作答区（第 1 小题）

**一、目录结构**

```text
.
├── PROJECT_RULES.md                        # 项目规则
├── README.md                               # 交付说明
├── 第三题-股票动量的简单分析.ipynb           # 作答 Notebook
├── data/                                   # 原始数据（只读）
│   └── 4_stock_return_value.xlsx
├── outputs/                                # 分析结果输出
│   ├── hl_cumulative.png
│   ├── virtual_account_nav.csv
│   ├── virtual_account_metrics.csv
│   ├── virtual_account_latest_holdings.csv
│   └── virtual_account_nav.png
├── process/                                # 过程记录
│   ├── AI交互记录.md
│   └── 迭代经验.md
└── scripts/                                # 探索与解题脚本（开发过程留档，非交付主流程）
```

**二、主要规则**（详见 `PROJECT_RULES.md`）

1. 原始数据 `data/4_stock_return_value.xlsx` 只读，任何分析结果写入 `outputs/`，不改写原始文件。
2. 读取后 `证券代码` 为 6 位字符串、`交易月份` 为整数 `YYYYMM`，`月个股流通市值`、`月个股总市值`、`回报率` 为 `float`；读取步骤不填充、不删除缺失值。
3. 缺失月份按股票补齐后，在股票内部 `ffill`，期初缺失保留；筛选出非缺失回报率观测 ≥ 36 个月的股票。
4. 阶段收益窗口含两端（如 `R(-3,-1)` 是 `t-3, t-2, t-1` 三个月），历史不足或窗口含缺失则为空。
5. 分组边界：低组 ≤ 25% 分位数，25% < 中组 ≤ 75%，高组 > 75%；H-L = 高组等权收益 − 低组等权收益。
6. 虚拟盘成本、换手率、净值公式与输出文件名均固定，见规则文件第 2、4 节。
7. 过程记录与迭代经验只记录本项目真实发生的内容，不写系统内部信息，也不写本机绝对路径。

**三、规则文件与记录存放位置**

- 规则文件：`PROJECT_RULES.md`（项目根目录）
- 交互记录：`process/AI交互记录.md`
- 迭代经验：`process/迭代经验.md`

**四、我如何验证对规则的理解**

我先通读 `PROJECT_RULES.md`，在下面用检查代码核对目录、关键文件与规则文件是否齐全；再用自己的话在下方逐条复述关键口径，与题面要求逐条对照，确认无误后才开始第 2 小题。
""")

cell_q1_check = code(r"""
import os
from pathlib import Path

root = Path(".")
need_dirs = ["data", "outputs", "process", "scripts"]
need_files = ["PROJECT_RULES.md", "data/4_stock_return_value.xlsx",
              "第三题-股票动量的简单分析.ipynb", "process/AI交互记录.md", "process/迭代经验.md"]
need_files += ["scripts/build_notebook.py", "scripts/explore.py", "scripts/proto3.py", "scripts/proto4.py"]

print("=== 目录存在性 ===")
for d in need_dirs:
    print(f"{d:<10} -> {'OK' if (root / d).is_dir() else 'MISSING'}")

print("=== 关键文件存在性 ===")
for f in need_files:
    print(f"{f:<36} -> {'OK' if (root / f).exists() else 'MISSING'}")

rules_text = (root / "PROJECT_RULES.md").read_text(encoding="utf-8")
keywords = ["只读", "6 位字符串", "浮动", "36", "ffill", "25%", "75%", "H-L",
            "100 万元", "0.10%", "换手率", "outputs/hl_cumulative.png",
            "virtual_account_nav.csv", "process/AI交互记录.md", "迭代经验"]
print("=== 规则要点覆盖 ===")
for k in keywords:
    print(f"{k:<28} -> {'OK' if k in rules_text else 'MISSING'}")
""")

# ---------------- 第 2 小题 ----------------
cell_q2_1 = code(r"""
import pandas as pd
import numpy as np
from pathlib import Path

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)

RAW_PATH = Path("data") / "4_stock_return_value.xlsx"
OUT_DIR = Path("outputs")
OUT_DIR.mkdir(exist_ok=True)

# ---- 读取：仅做读取与类型转换，不填充、不删除 ----
raw = pd.read_excel(RAW_PATH, sheet_name=0)
print("原始数据形状：", raw.shape)
print("原始列名：", list(raw.columns))
print("原始 dtypes：")
print(raw.dtypes)

# 检查是否存在非数值文本（如 #、&、$），统一按缺失处理
stock_ret_val = raw.copy()
for col in ["月个股流通市值", "月个股总市值", "回报率"]:
    non_num = stock_ret_val[col][pd.to_numeric(stock_ret_val[col], errors="coerce").isna()
                               & stock_ret_val[col].notna()]
    if len(non_num):
        print(f"[提示] {col} 含 {len(non_num)} 个非数值文本：{non_num.unique().tolist()} -> 视为缺失")
    stock_ret_val[col] = pd.to_numeric(stock_ret_val[col], errors="coerce").astype("float64")

stock_ret_val["证券代码"] = stock_ret_val["证券代码"].astype(str).str.zfill(6)
stock_ret_val["交易月份"] = stock_ret_val["交易月份"].astype("int64")

print("转换后 dtypes：")
print(stock_ret_val.dtypes)
print("转换后缺失值统计：")
print(stock_ret_val.isna().sum())
print("证券代码示例：", stock_ret_val["证券代码"].head(3).tolist(), "| 股票数：", stock_ret_val["证券代码"].nunique())
""")

cell_q2_1b = code(r"""
# ---- 连续性检查：月份转序号，差值 > 1 即不连续（每只股票首条不计） ----
def month_to_index(s):
    y = s // 100
    m = s % 100
    return (y - 1) * 12 + (m - 1)

chk = stock_ret_val.sort_values(["证券代码", "交易月份"]).copy()
chk["_m_idx"] = month_to_index(chk["交易月份"])
chk["_prev_idx"] = chk.groupby("证券代码")["_m_idx"].shift(1)
chk["_gap"] = chk["_m_idx"] - chk["_prev_idx"]

disc = chk[chk["_prev_idx"].notna() & (chk["_gap"] > 1)].copy()
disc_records = disc[["证券代码", "交易月份", "_gap"]].rename(columns={"_gap": "间隔月数"})
disc_records = disc_records.reset_index(drop=True)

print("不连续记录数：", len(disc_records))
print("涉及股票数：", disc_records["证券代码"].nunique())
print("间隔月数分布：")
print(disc_records["间隔月数"].value_counts().sort_index().to_string())
print("\n前 10 条不连续记录：")
print(disc_records.head(10).to_string(index=False))
""")

cell_q2_2 = code(r"""
# ---- 补齐每只股票最早到最晚月份的完整序列，再 ffill（期初缺失保留） ----
def build_full_panel(df):
    frames = []
    for code, g in df.groupby("证券代码", sort=True):
        g = g.sort_values("交易月份").drop_duplicates("交易月份")
        lo, hi = g["交易月份"].min(), g["交易月份"].max()
        i0 = month_to_index(pd.Series([lo])).iloc[0]
        i1 = month_to_index(pd.Series([hi])).iloc[0]
        mons = [((i // 12) + 1) * 100 + (i % 12) + 1 for i in range(i0, i1 + 1)]
        gg = g.set_index("交易月份").reindex(mons)
        gg["证券代码"] = code
        gg.index.name = "交易月份"
        frames.append(gg.reset_index())
    full = pd.concat(frames, ignore_index=True)
    full = full.sort_values(["证券代码", "交易月份"]).reset_index(drop=True)
    for col in ["月个股流通市值", "月个股总市值", "回报率"]:
        full[col] = full.groupby("证券代码")[col].ffill()
    return full

stock_ret_val = build_full_panel(stock_ret_val)
stock_ret_val = stock_ret_val.sort_values(["证券代码", "交易月份"]).reset_index(drop=True)

print("补齐后行数：", len(stock_ret_val), "| 股票数：", stock_ret_val["证券代码"].nunique())
print("补齐后缺失值统计：")
print(stock_ret_val.isna().sum())
print("\n处理后的 stock_ret_val.info()：")
stock_ret_val.info()
""")

cell_q2_3 = code(r"""
# ---- 筛选至少 36 个月非缺失回报率的股票 ----
non_null_ret_cnt = stock_ret_val.groupby("证券代码")["回报率"].apply(lambda s: s.notna().sum())
keep_codes = non_null_ret_cnt[non_null_ret_cnt >= 36].index

stock_ret_val = (stock_ret_val[stock_ret_val["证券代码"].isin(keep_codes)]
                 .sort_values(["证券代码", "交易月份"])
                 .reset_index(drop=True))

print("全部股票数：", non_null_ret_cnt.shape[0])
print("非缺失回报率 >= 36 个月的股票数：", len(keep_codes))
print("筛选后行数：", len(stock_ret_val))
print("筛选后非缺失回报率观测数：", int(stock_ret_val["回报率"].notna().sum()))
""")

cell_q2_4 = code(r"""
stock_ret_val = stock_ret_val.sort_values(["证券代码", "交易月份"]).reset_index(drop=True)
print("整理后 stock_ret_val.info()：")
stock_ret_val.info()
print("\n前 10 行：")
print(stock_ret_val.head(10).to_string())
""")

cell_q2_5 = code(r"""
# ---- 阶段累积收益：窗口 t-a 至 t-b（含两端），滚动长度 a-b+1，右移 b 期 ----
WINDOWS = {"R(-3,-1)": (-3, -1), "R(-6,-1)": (-6, -1),
           "R(-12,-7)": (-12, -7), "R(-36,-25)": (-36, -25)}

def stage_return(s, a, b):
    w = b - a + 1
    roll = s.rolling(w, min_periods=w).apply(lambda x: np.prod(1 + x) - 1, raw=True)
    return roll.shift(-b)

for name, (a, b) in WINDOWS.items():
    stock_ret_val[name] = stock_ret_val.groupby("证券代码")["回报率"].transform(lambda s: stage_return(s, a, b))

print("stock_ret_val.describe()：")
print(stock_ret_val.describe().to_string())
print("\nstock_ret_val.info()：")
stock_ret_val.info()
""")

cell_q2_5b = code(r"""
# ---- 交叉核对：用纯 Python 循环逐月复利，与滚动实现逐行比较 ----
def naive_stage(series, a, b):
    v = series.to_numpy(dtype=float)
    n = len(v)
    out = np.full(n, np.nan)
    for i in range(n):
        lo, hi = i + a, i + b
        if lo < 0 or hi >= n:
            continue
        win = v[lo:hi + 1]
        if np.isnan(win).any():
            continue
        out[i] = np.prod(1.0 + win) - 1.0
    return out

mismatch = 0
for name, (a, b) in WINDOWS.items():
    ref = stock_ret_val.groupby("证券代码")["回报率"].transform(lambda s: pd.Series(naive_stage(s, a, b), index=s.index))
    diff = np.nanmax(np.abs(ref.to_numpy() - stock_ret_val[name].to_numpy()))
    nmis = int((~np.isclose(ref, stock_ret_val[name], equal_nan=True)).sum())
    mismatch += nmis
    print(f"{name:<12} 最大绝对误差={diff:.3e}  不一致行数={nmis}")
print("总不一致行数：", mismatch)
""")

cell_q2_5c = code(r"""
# 抽查一只股票的一个月份，手工验证 R(-12,-7) 与 R(-36,-25)
code, t = "000001", 201506
g = stock_ret_val[stock_ret_val["证券代码"] == code].set_index("交易月份")
idx = list(g.index).index(t)
ret = g["回报率"].to_numpy()
def mono(t_pos, a, b):
    return np.prod(1 + ret[t_pos + a: t_pos + b + 1]) - 1
print(code, t, "手工 R(-12,-7) =", mono(idx, -12, -7), "| 表中 =", g.loc[t, "R(-12,-7)"])
print(code, t, "手工 R(-36,-25) =", mono(idx, -36, -25), "| 表中 =", g.loc[t, "R(-36,-25)"])
""")

# ---------------- 第 3 小题 ----------------
cell_q3_1 = code(r"""
HL_NAMES = list(WINDOWS.keys())  # 四个指标变量名

hl_dict = {}
hl_group_detail = {}

for name in HL_NAMES:
    d = stock_ret_val[["交易月份", "证券代码", name, "回报率"]].dropna().copy()
    rows = []
    for m, g in d.groupby("交易月份", sort=True):
        q25 = g[name].quantile(0.25, interpolation="linear")
        q75 = g[name].quantile(0.75, interpolation="linear")
        low = g[g[name] <= q25]["回报率"]
        mid = g[(g[name] > q25) & (g[name] <= q75)]["回报率"]
        high = g[g[name] > q75]["回报率"]
        n_valid = len(g)
        assert len(low) + len(mid) + len(high) == n_valid, (name, m)
        hl = high.mean() - low.mean() if (len(high) > 0 and len(low) > 0) else np.nan
        rows.append(dict(交易月份=m, q25=q25, q75=q75, n_low=len(low), n_mid=len(mid),
                         n_high=len(high), ret_low=low.mean(), ret_mid=mid.mean(),
                         ret_high=high.mean(), hl=hl))
    detail = pd.DataFrame(rows).set_index("交易月份")
    hl_group_detail[name] = detail
    hl_dict[f"{name} H-L"] = detail["hl"]
    print(f"{name:<12} 有效月份数={len(detail):3d}  首月={detail.index.min()}  末月={detail.index.max()}  "
          f"样本数范围=[{detail['n_low'].min() + detail['n_mid'].min() + detail['n_high'].min()}, "
          f"{detail['n_low'].max() + detail['n_mid'].max() + detail['n_high'].max()}]  H-L 缺失月数={int(detail['hl'].isna().sum())}")

hl_ports_df = pd.DataFrame(hl_dict).sort_index()
hl_ports_df.index.name = "交易月份"
print("\nhl_ports_df.shape =", hl_ports_df.shape)
print("info():")
hl_ports_df.info()
print("\ndescribe():")
print(hl_ports_df.describe().to_string())
""")

cell_q3_2 = code(r"""
# ---- 计算四个组合的累计收益率：从首个有值月份起，(1+r) 连乘 - 1，缺失月份留空 ----
hl_cum_df = pd.DataFrame(index=hl_ports_df.index)
for col in hl_ports_df.columns:
    r = hl_ports_df[col]
    cum = (1.0 + r).cumprod() - 1.0
    # 首个有值前的月份本来为 NaN (cumprod 会保留 NaN)，缺失月份留空
    hl_cum_df[col] = cum

print("hl_cum_df.tail(5)：")
print(hl_cum_df.tail(5).to_string())
print("\n各组合期末累计收益率：")
for col in hl_ports_df.columns:
    print(f"{col:<16} {hl_cum_df[col].iloc[-1]: .4%}")
print("\n首个有效月份：")
first_valid = {c: hl_ports_df[c].first_valid_index() for c in hl_ports_df.columns}
print(first_valid)
""")

cell_q3_3 = code(r"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# 中文字体（优先使用系统常见中文字体）
zh_fonts = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
available = {f.name for f in font_manager.fontManager.ttflist}
for f in zh_fonts:
    if f in available:
        plt.rcParams["font.sans-serif"] = [f]
        break
plt.rcParams["axes.unicode_minus"] = False

fig, ax = plt.subplots(figsize=(11, 5.5), dpi=150)
x = hl_cum_df.index.to_numpy()
for col in hl_cum_df.columns:
    ax.plot(x, hl_cum_df[col].to_numpy() * 100, label=col, linewidth=1.6)
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
ax.set_xlabel("交易月份")
ax.set_ylabel("累计收益率（%）")
ax.set_title("四个 H-L 多空组合累计收益率曲线")
ax.legend(loc="upper left", frameon=False)
ax.grid(alpha=0.3)
xt = x[::12]
ax.set_xticks(xt)
ax.set_xticklabels([str(v) for v in xt], rotation=45, ha="right", fontsize=8)
fig.tight_layout()
fig.savefig(OUT_DIR / "hl_cumulative.png", bbox_inches="tight")
plt.show()
print("已保存：outputs/hl_cumulative.png")
""")

# ---------------- 第 4 小题 ----------------
cell_q4_md_top = md(r"""
## 第 4 小题（补充）　虚拟盘账户与运行成果

初始虚拟资金 100 万元，模拟 2010-01 至 2019-12 共 120 个月。以 `R(-12,-7)` 为策略指标：每月取当月全部可交易样本（`R(-12,-7)` 与当月回报率均非缺失）的 75% 分位数为阈值，选指标大于阈值的高动量组全部股票等权持有，下月按新名单等权调仓。单边交易成本 0.10%，首月只计买入；换手率 = $0.5\times\sum\lvert w^{target}-w^{drift}\rvert$（首月记 1），次月成本 = $0.20\%\times$ 换手率 $\times$ 期初净值；当月净收益率 = $(1+r^{gross})\times(1-\text{cost}/NAV_{t-1})-1$，净值逐月复利。基准为同月全部可交易股票等权（不计成本）。
""")

cell_q4_1 = code(r"""
START_M, END_M = 201001, 201912
months = [((i // 12) + 1) * 100 + (i % 12) + 1
          for i in range(month_to_index(pd.Series([START_M])).iloc[0],
                         month_to_index(pd.Series([END_M])).iloc[0] + 1)]
print("模拟月份数：", len(months), "| 首月：", months[0], "| 末月：", months[-1])

IND = "R(-12,-7)"
ret_panel = stock_ret_val.pivot(index="交易月份", columns="证券代码", values="回报率").reindex(months)
ind_panel = stock_ret_val.pivot(index="交易月份", columns="证券代码", values=IND).reindex(months)
print("回报率面板：", ret_panel.shape, "| 指标面板：", ind_panel.shape)
print("月份齐全性：", ret_panel.index.equals(pd.Index(months)))
""")

cell_q4_2 = code(r"""
INIT_CAP = 1_000_000.0
BUY_COST = 0.0010
SELL_COST = 0.0010

def run_virtual_account(ret_panel, ind_panel, init_cap=INIT_CAP,
                        buy_cost=BUY_COST, sell_cost=SELL_COST):
    nav = init_cap
    bench_nav = init_cap
    prev_hold_val = {}          # 上月末各股票持仓市值
    records = []
    holdings_log = {}

    for k, m in enumerate(ret_panel.index):
        r_m = ret_panel.loc[m]
        ind_m = ind_panel.loc[m]
        tradable = ind_m.notna() & r_m.notna()          # 当月可交易样本
        q75 = ind_m[tradable].quantile(0.75, interpolation="linear")
        picked = ind_m[tradable & (ind_m > q75)].index
        picked = sorted(picked)
        n_hold = len(picked)
        w_target = {c: 1.0 / n_hold for c in picked}

        # 上月持仓按当月收益漂移后的权重
        drift_val = {}
        for c, v in prev_hold_val.items():
            mv = v * (1.0 + r_m[c]) if pd.notna(r_m.get(c, np.nan)) else v
            drift_val[c] = mv
        tot = sum(drift_val.values())
        w_drift = {c: v / tot for c, v in drift_val.items()} if tot > 0 else {}

        # 换手率与成本
        if k == 0:
            turnover = 1.0
            cost = buy_cost * init_cap * turnover
        else:
            allc = set(w_target) | set(w_drift)
            turnover = 0.5 * sum(abs(w_target.get(c, 0.0) - w_drift.get(c, 0.0)) for c in allc)
            cost = (buy_cost + sell_cost) * turnover * nav

        gross_r = r_m[picked].mean()
        net_r = (1.0 + gross_r) * (1.0 - cost / nav) - 1.0
        nav_new = nav * (1.0 + net_r)

        bench_r = r_m[tradable].mean()
        bench_nav_new = bench_nav * (1.0 + bench_r)

        records.append(dict(交易月份=m, n_hold=n_hold, q75=q75, gross_r=gross_r,
                            turnover=turnover, cost=cost, net_r=net_r,
                            nav_begin=nav, nav_end=nav_new,
                            bench_r=bench_r, bench_nav_end=bench_nav_new))
        holdings_log[m] = dict(picked=picked, w_target=w_target)

        prev_hold_val = {c: nav_new * w for c, w in w_target.items()}
        nav, bench_nav = nav_new, bench_nav_new

    df = pd.DataFrame(records).set_index("交易月份")
    return df, holdings_log

va_df, holdings_log = run_virtual_account(ret_panel, ind_panel)
print(va_df.head(6).to_string())
print("\n首月：", va_df.index[0], "| 持仓数 =", int(va_df.iloc[0]["n_hold"]),
      "| 净值 =", va_df.iloc[0]["nav_end"])
print("期末：", va_df.index[-1], "| 持仓数 =", int(va_df.iloc[-1]["n_hold"]),
      "| 净值 =", va_df.iloc[-1]["nav_end"])
print("行数：", len(va_df))
""")

cell_q4_3 = code(r"""
def perf_metrics(nav_series, month_ret, init_cap=INIT_CAP):
    end_val = nav_series.iloc[-1]
    cum_ret = end_val / init_cap - 1.0
    n_months = len(nav_series)
    years = n_months / 12.0
    ann_ret = (end_val / init_cap) ** (1.0 / years) - 1.0
    ann_vol = month_ret.std(ddof=1) * np.sqrt(12)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else np.nan
    cummax = nav_series.cummax()
    drawdown = nav_series / cummax - 1.0
    mdd = drawdown.min()
    calmar = ann_ret / abs(mdd) if mdd < 0 else np.nan
    win_rate = (month_ret > 0).mean()
    return dict(期末资金=end_val, 累计收益率=cum_ret, 年化收益率=ann_ret,
                年化波动率=ann_vol, 夏普比率=sharpe, 最大回撤=mdd,
                卡玛比率=calmar, 月度胜率=win_rate)

strat = perf_metrics(va_df["nav_end"], va_df["net_r"])
bench = perf_metrics(va_df["bench_nav_end"], va_df["bench_r"])
metrics_df = pd.DataFrame({"策略": strat, "等权基准": bench})
metrics_df.index.name = "指标"
print("绩效指标：")
print(metrics_df.to_string(float_format=lambda v: f"{v:,.4f}"))
""")

cell_q4_4 = code(r"""
# 导出：逐月净值与成本明细
nav_out = va_df[["nav_begin", "nav_end", "gross_r", "turnover", "cost", "net_r",
                 "bench_r", "bench_nav_end", "n_hold", "q75"]].copy()
nav_out["nav"] = va_df["nav_end"]
nav_out = nav_out.reset_index()
nav_out.to_csv(OUT_DIR / "virtual_account_nav.csv", index=False, encoding="utf-8-sig")

# 导出：绩效指标
metrics_long = pd.DataFrame({
    "指标": metrics_df.index,
    "策略": metrics_df["策略"].to_numpy(),
    "等权基准": metrics_df["等权基准"].to_numpy(),
})
metrics_long.to_csv(OUT_DIR / "virtual_account_metrics.csv", index=False, encoding="utf-8-sig")

# 导出：最新一期持仓
last_m = va_df.index[-1]
last_nav = va_df.loc[last_m, "nav_end"]
last_pick = holdings_log[last_m]["picked"]
hold_df = pd.DataFrame({"交易月份": last_m, "证券代码": last_pick})
hold_df["排名"] = range(1, len(hold_df) + 1)
hold_df["目标权重"] = 1.0 / len(hold_df)
hold_df["当月回报率"] = ret_panel.loc[last_m, last_pick].to_numpy()
hold_df["R(-12,-7)"] = ind_panel.loc[last_m, last_pick].to_numpy()
hold_df["持仓市值"] = last_nav * hold_df["目标权重"]
hold_df.to_csv(OUT_DIR / "virtual_account_latest_holdings.csv", index=False, encoding="utf-8-sig")
print("最新一期：", last_m, "| 持仓数量：", len(hold_df))
print(hold_df.head(10).to_string(index=False))
""")

cell_q4_5 = code(r"""
print("=== 虚拟盘 vs 等权基准 绩效对比 ===")
display_df = metrics_df.copy()
display_df = display_df.rename(columns={"策略": "高动量策略（含成本）", "等权基准": "等权基准（不含成本）"})
for c in ["期末资金"]:
    display_df[c] = display_df[c].map(lambda v: f"{v:,.2f}")
for c in ["累计收益率", "年化收益率", "年化波动率", "最大回撤", "月度胜率"]:
    display_df[c] = display_df[c].map(lambda v: f"{v:.2%}")
for c in ["夏普比率", "卡玛比率"]:
    display_df[c] = display_df[c].map(lambda v: f"{v:.3f}")
display(display_df)

print("\n=== 最新一期持仓情况（%s） ===" % last_m)
print("持仓证券数量：", len(hold_df))
print("单只目标权重：", f"{hold_df['目标权重'].iloc[0]:.4%}")
print("期末资金：", f"{va_df.loc[last_m, 'nav_end']:,.2f}")
print(hold_df.head(10).to_string(index=False))
print("\n首月净值：", f"{va_df.iloc[0]['nav_end']:,.2f}",
      "| 首月净收益率：", f"{va_df.iloc[0]['net_r']:.2%}",
      "| 首月毛收益率：", f"{va_df.iloc[0]['gross_r']:.2%}")
""")

cell_q4_6 = code(r"""
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), dpi=150, sharex=True,
                               gridspec_kw=dict(height_ratios=[2, 1]))

x = va_df.index.to_numpy()
nav_wan = va_df["nav_end"].to_numpy() / 10000
bench_wan = va_df["bench_nav_end"].to_numpy() / 10000
ax1.plot(x, nav_wan, label="高动量策略（含交易成本）", linewidth=1.6)
ax1.plot(x, bench_wan, label="等权基准（不含成本）", linewidth=1.4, linestyle="--")
ax1.set_ylabel("净值（万元）")
ax1.set_title("虚拟盘账户净值与回撤（2010-01 至 2019-12）")
ax1.legend(loc="upper left", frameon=False)
ax1.grid(alpha=0.3)

nav_series = va_df["nav_end"]
dd = (nav_series / nav_series.cummax() - 1.0) * 100
ax2.fill_between(x, dd.to_numpy(), 0, color="#d9534f", alpha=0.45)
ax2.set_ylabel("回撤（%）")
ax2.set_xlabel("交易月份")
ax2.grid(alpha=0.3)
ax2.set_xticks(x[::6])
ax2.set_xticklabels([str(v) for v in x[::6]], rotation=45, ha="right", fontsize=7)

fig.tight_layout()
fig.savefig(OUT_DIR / "virtual_account_nav.png", bbox_inches="tight")
plt.show()
print("已保存：outputs/virtual_account_nav.png")
""")

cell_q4_7 = code(r"""
# ---- 结果一致性校验 ----
checks = []
checks.append(("月份数=120", len(va_df) == 120))
checks.append(("每月持仓数>0", (va_df["n_hold"] > 0).all()))
checks.append(("换手率在[0,2]", ((va_df["turnover"] >= 0) & (va_df["turnover"] <= 2.0000001)).all()))
nav_rec = INIT_CAP
ok_nav = True
for i, (m, row) in enumerate(va_df.iterrows()):
    nav_rec = nav_rec * (1.0 + row["net_r"])
    if not np.isclose(nav_rec, row["nav_end"], rtol=1e-12, atol=1e-6):
        ok_nav = False
checks.append(("净值逐月复利一致", ok_nav))
checks.append(("首月成本=买入0.10%×100万",
               np.isclose(va_df.iloc[0]["cost"], 0.001 * INIT_CAP) and np.isclose(va_df.iloc[0]["turnover"], 1.0)))
checks.append(("首月净收益公式",
               np.isclose(va_df.iloc[0]["net_r"], (1 + va_df.iloc[0]["gross_r"]) * (1 - 0.001) - 1)))
# 导出文件核对
for fname, nrow in [("virtual_account_nav.csv", 120),
                    ("virtual_account_metrics.csv", 8),
                    ("virtual_account_latest_holdings.csv", int(va_df.iloc[-1]["n_hold"])),
                    ("virtual_account_nav.png", None), ("hl_cumulative.png", None)]:
    p = OUT_DIR / fname
    exists = p.exists()
    checks.append((f"文件存在 {fname}", exists))
    if exists and nrow is not None:
        got = len(pd.read_csv(p))
        checks.append((f"行数 {fname}={nrow}", got == nrow))
for name, ok in checks:
    print(("PASS" if ok else "FAIL"), "|", name)
""")

# ---------------- 第 5 小题 说明 ----------------
cell_q5_md = md(r"""
## 交付说明与过程记录

- 文件入口：`README.md`（目录入口、数据来源、运行方法、主要结果）
- 项目规则：`PROJECT_RULES.md`
- 交互记录：`process/AI交互记录.md`
- 迭代经验：`process/迭代经验.md`
- 主要输出：`outputs/hl_cumulative.png`、`outputs/virtual_account_nav.csv`、`outputs/virtual_account_metrics.csv`、`outputs/virtual_account_latest_holdings.csv`、`outputs/virtual_account_nav.png`
- 对话截图：`process/对话截图/`（启动指令、执行过程、最终回复，共 10 张，含截图清单）

运行方式：用 Jupyter 打开本 Notebook 后"重启内核并运行所有单元格"，即可按第 1—4 小题顺序复现全部分析与输出文件；原始数据 `data/4_stock_return_value.xlsx` 全程只读。
""")

# ---------------- 插入到 Notebook ----------------
cells = nb["cells"]
# 找到各 markdown 单元格位置
def find(substr):
    for i, c in enumerate(cells):
        if c["cell_type"] == "markdown" and substr in "".join(c["source"]):
            return i
    raise KeyError(substr)

i_q1 = find("作答区")
i_q2_c1 = find("（1）检查每只股票")
i_q2_c2 = find("（2）将每只股票")
i_q2_c3 = find("（3）基于上一步")
i_q2_c4 = find("（4）完成上述处理")
i_q2_c5 = find("（5）个股")
i_q3 = find("## 第 3 小题")
i_q3_plot = find("### 绘制累计收益曲线")

new_cells = list(cells)
# insert from bottom to top
def insert_after(idx, cells_to_add):
    new_cells[idx + 1:idx + 1] = cells_to_add

insert_after(i_q3_plot, [cell_q3_2, cell_q3_3])
insert_after(i_q3, [cell_q3_1])
insert_after(i_q2_c5, [cell_q2_5, cell_q2_5b, cell_q2_5c])
insert_after(i_q2_c4, [cell_q2_4])
insert_after(i_q2_c3, [cell_q2_3])
insert_after(i_q2_c2, [cell_q2_2])
insert_after(i_q2_c1, [cell_q2_1, cell_q2_1b])
insert_after(i_q1, [cell_q1_answer, cell_q1_check])
# Q4 at end
new_cells.append(cell_q4_md_top)
for c in [cell_q4_1, cell_q4_2, cell_q4_3, cell_q4_4, cell_q4_5, cell_q4_6, cell_q4_7]:
    new_cells.append(c)
new_cells.append(cell_q5_md)

# 原空代码单元格清理：保留但保持为空会报错？检查
for c in new_cells:
    if c["cell_type"] == "code" and not "".join(c["source"]).strip():
        c["source"] = ["# （题目占位单元格）\n"]

nb["cells"] = new_cells
DST.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", DST, "cells:", len(new_cells))
