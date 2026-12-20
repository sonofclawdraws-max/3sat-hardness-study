import json, sys
import numpy as np, pandas as pd
from scipy import stats

df = pd.read_csv("results.csv")
df["sat"] = df["sat"].map({True: 1, False: 0, "True": 1, "False": 0})
out = {}
out["n_instances"] = len(df)
out["timeouts"] = int(df["timeout"].astype(str).eq("True").sum())
out["sat_total"] = int(df["sat"].sum()); out["unsat_total"] = int((df["sat"] == 0).sum())

# 1. P(SAT) and median decisions per (family, n, alpha)
g = df.groupby(["family", "n", "alpha"])
curve = g.agg(p_sat=("sat", "mean"), med_dec=("conflicts", "median"), med_decisions=("decisions","median"),
              mean_dec=("conflicts", "mean"), q90_dec=("conflicts", lambda x: np.quantile(x, .9)),
              med_secs=("secs", "median"), reps=("sat", "size")).reset_index()
curve.to_csv("curve.csv", index=False)

# 2. crossover alpha (P=0.5) by linear interpolation; effort peak alpha
def cross(sub):
    sub = sub.sort_values("alpha"); a, p = sub.alpha.values, sub.p_sat.values
    for i in range(len(a) - 1):
        if p[i] >= .5 > p[i + 1]:
            return float(a[i] + (p[i] - .5) / (p[i] - p[i + 1]) * (a[i + 1] - a[i]))
    return None
xs = []
for (f, n), sub in curve.groupby(["family", "n"]):
    pk = sub.loc[sub.mean_dec.idxmax()]
    xs.append(dict(family=f, n=int(n), alpha_c=cross(sub), peak_alpha=float(pk.alpha),
                   peak_med_dec=float(pk.med_dec), peak_mean_conf=float(pk.mean_dec)))
xs = pd.DataFrame(xs); xs.to_csv("thresholds.csv", index=False)
out["thresholds"] = xs.to_dict("records")

# 3. scaling of peak effort with n (block E, n>=40): fit log2(peak median decisions) = a + b n
sc = {}
for f, sub in xs[xs.n >= 40].groupby("family"):
    s = stats.linregress(sub.n, np.log2(sub.peak_mean_conf.clip(lower=1)))
    sc[f] = dict(bits_per_var=s.slope, doubling_every_vars=(1 / s.slope if s.slope > 0 else None), r2=s.rvalue ** 2)
out["peak_scaling"] = sc

# 4. SAT vs UNSAT effort near threshold (uniform, alpha in 4.2-4.4)
u = df[(df.family == "uniform") & df.alpha.between(4.2, 4.4)]
su = u.groupby(["n", "sat"]).conflicts.median().unstack()
su.columns = ["unsat_med", "sat_med"]; su = su.reset_index()
su.to_csv("sat_vs_unsat.csv", index=False); out["sat_vs_unsat_uniform"] = su.to_dict("records")

# 5. treewidth
S = df[df.block == "S"]
tw = S[S.n <= 16].groupby(["family", "n", "alpha"]).agg(
    tw=("tw_exact", "mean"), lb=("tw_lb", "mean"), ub=("tw_ub", "mean")).reset_index()
tw.to_csv("tw_small.csv", index=False)
ex = S[S.n <= 16]
out["tw_heuristic_check"] = dict(
    instances=len(ex), ub_exact_frac=float((ex.tw_ub == ex.tw_exact).mean()),
    ub_mean_excess=float((ex.tw_ub - ex.tw_exact).mean()),
    lb_exact_frac=float((ex.tw_lb == ex.tw_exact).mean()),
    lb_mean_short=float((ex.tw_exact - ex.tw_lb).mean()))
E = df[(df.block == "E") & df.tw_ub.notna()]
twb = E.groupby(["family", "n", "alpha"]).agg(lb=("tw_lb", "mean"), ub=("tw_ub", "mean"),
                                               med_dec=("conflicts", "median")).reset_index()
twb.to_csv("tw_bounds.csv", index=False)
# effort vs treewidth at fixed n=100, near peak alpha (4.0-4.7), pooled families
pk = E[(E.n == 100) & E.alpha.between(4.0, 4.7)]
r = stats.spearmanr(pk.tw_ub, np.log2(pk.conflicts + 1))
out["effort_vs_twub_n100"] = dict(spearman=r.statistic, p=r.pvalue, N=len(pk))
per = {}
for f, s in pk.groupby("family"):
    rr = stats.spearmanr(s.tw_ub, s.conflicts)
    per[f] = dict(spearman=rr.statistic, N=len(s), med_twub=float(s.tw_ub.median()), med_conf=float(s.conflicts.median()))
out["effort_vs_twub_n100_by_family"] = per

# 6. counts at n=20
C = S[(S.n == 20)].copy()
C["log2count"] = np.log2(C["count"].where(C["count"] > 0))
C["bb_frac"] = C["backbone"] / C["n"]
cc = C.groupby(["family", "alpha"]).agg(p_sat=("sat", "mean"), med_log2count=("log2count", "median"),
                                         med_bb=("bb_frac", "median")).reset_index()
cc["entropy_per_var"] = cc.med_log2count / 20
cc.to_csv("counts_n20.csv", index=False)
# effort vs #solutions among SAT instances, all small n near threshold
SS = S[(S.sat == 1) & S.alpha.between(3.8, 4.7)]
r = stats.spearmanr(np.log2(SS["count"]), SS.conflicts)
out["effort_vs_count_small_sat"] = dict(spearman=r.statistic, p=r.pvalue, N=len(SS))
rb = stats.spearmanr(SS["backbone"], SS.conflicts)
out["effort_vs_backbone_small_sat"] = dict(spearman=rb.statistic, p=rb.pvalue, N=len(SS))
json.dump(out, open("summary.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
