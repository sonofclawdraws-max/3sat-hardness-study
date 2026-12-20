"""Follow-up 3 analysis: compare plain DPLL (results.csv) with MiniSat/CaDiCaL (cdcl_results.csv)."""
import json, numpy as np, pandas as pd
from scipy import stats
a = pd.read_csv("results.csv"); b = pd.read_csv("cdcl_results.csv")
k = ["family", "n", "alpha", "rep"]
d = a.merge(b.drop(columns=["block", "sat"]), on=k)
out = {"instances": len(d), "agree_all": int(d.agrees_with_dpll.sum())}
# 1. banded tail
tail = d[(d.family == "banded") & (d.conflicts > 1000)]
out["banded_tail"] = dict(count=len(tail), dpll_total=int(tail.conflicts.sum()),
    minisat_total=int(tail.minisat_conflicts.sum()), cadical_total=int(tail.cadical_conflicts.sum()),
    dpll_max=int(tail.conflicts.max()), minisat_max=int(tail.minisat_conflicts.max()),
    cadical_max=int(tail.cadical_conflicts.max()))
w = d.loc[d.conflicts.idxmax()]
out["worst_dpll_instance"] = {c: (w[c].item() if hasattr(w[c], "item") else w[c]) for c in k + ["conflicts", "minisat_conflicts", "cadical_conflicts"]}
# 2. peak mean conflicts by family at n=150, per solver
pk = {}
for s, col in [("dpll", "conflicts"), ("minisat", "minisat_conflicts"), ("cadical", "cadical_conflicts")]:
    g = d[d.n == 150].groupby(["family", "alpha"])[col].mean().groupby("family").max()
    pk[s] = g.round(1).to_dict()
out["peak_mean_conflicts_n150"] = pk
# hardest single instance per family under minisat
out["max_conflicts_by_family"] = {s: d.groupby("family")[c].max().to_dict() for s, c in
    [("dpll", "conflicts"), ("minisat", "minisat_conflicts"), ("cadical", "cadical_conflicts")]}
# 3. growth rate: peak mean conflicts vs n (n>=40), doubling length
gr = {}
for fam in d.family.unique():
    gr[fam] = {}
    for s, col in [("dpll", "conflicts"), ("minisat", "minisat_conflicts")]:
        p = d[(d.family == fam) & (d.n >= 40)].groupby(["n", "alpha"])[col].mean().groupby("n").max()
        p = p[p > 0]
        if len(p) >= 4:
            sl, ic, r, *_ = stats.linregress(p.index, np.log2(p.values))
            gr[fam][s] = dict(doubling_vars=round(1 / sl, 1) if sl > 0 else None, r2=round(r * r, 4))
out["growth"] = gr
# 4. treewidth vs effort, n=100, alpha 4.0-4.7, instances with tw_ub
t = d[(d.n == 100) & d.alpha.between(4.0, 4.7) & d.tw_ub.notna()]
tw = {"instances": len(t)}
for s, col in [("dpll", "conflicts"), ("minisat", "minisat_conflicts"), ("cadical", "cadical_conflicts")]:
    tw[s] = dict(pooled=round(stats.spearmanr(t.tw_ub, t[col])[0], 3),
                 within={f: round(stats.spearmanr(g.tw_ub, g[col])[0], 3) for f, g in t.groupby("family") if g.tw_ub.nunique() > 1})
    # per-family medians, to see family-level ordering
tw["family_median"] = t.groupby("family").agg(tw=("tw_ub", "median"), dpll=("conflicts", "median"),
    minisat=("minisat_conflicts", "median"), cadical=("cadical_conflicts", "median")).to_dict("index")
out["treewidth_vs_effort_n100_peak"] = tw
# same, all n>=40 pooled
t2 = d[(d.n >= 40) & d.alpha.between(4.0, 4.7) & d.tw_ub.notna()]
out["tw_pooled_n40plus_peak"] = {s: round(stats.spearmanr(t2.tw_ub, t2[c])[0], 3) for s, c in
    [("dpll", "conflicts"), ("minisat", "minisat_conflicts"), ("cadical", "cadical_conflicts")]}
# 5. UNSAT vs SAT near threshold, uniform n=150 alpha 4.2-4.3
u = d[(d.family == "uniform") & (d.n == 150) & d.alpha.between(4.2, 4.3)]
out["uniform_n150_threshold_median"] = u.groupby("sat")[["conflicts", "minisat_conflicts", "cadical_conflicts"]].median().to_dict("index")
json.dump(out, open("cdcl_summary.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
