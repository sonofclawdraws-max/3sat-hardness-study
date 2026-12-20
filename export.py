import json, math, pandas as pd, numpy as np
def code(*fs): return [dict(label=f, value=open(f).read(), type="code", lang="python") for f in fs]
def clean(v):
    if isinstance(v, (np.floating, float)): return None if math.isnan(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)): return int(v)
    return v
def dump(name, df, meta):
    rows = [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]
    json.dump(dict(rows=rows, meta=meta), open(f"export/{name}.json", "w"))
base = code("analyze.py", "export.py")
full = code("satlab.py", "run.py", "analyze.py", "export.py")
c = pd.read_csv("curve.csv").rename(columns=dict(med_dec="med_conf", mean_dec="mean_conf", q90_dec="q90_conf"))
dump("curve", c[["family","n","alpha","reps","p_sat","med_conf","mean_conf","q90_conf","med_decisions","med_secs"]], full)
t = pd.read_csv("thresholds.csv").rename(columns=dict(peak_med_dec="peak_med_conf"))
dump("thresholds", t, base)
ts = pd.read_csv("tw_small.csv").rename(columns=dict(tw="exact"))
tb = pd.read_csv("tw_bounds.csv").drop(columns=["med_dec"]); tb["exact"] = np.nan
dump("treewidth", pd.concat([ts, tb])[["family","n","alpha","exact","lb","ub"]], base)
dump("counts20", pd.read_csv("counts_n20.csv"), base)
dump("satunsat", pd.read_csv("sat_vs_unsat.csv"), base)
dump("banded_dp", pd.read_csv("banded_dp.csv"), code("banddp.py"))
s = json.load(open("summary.json"))
sc = pd.DataFrame([dict(family=f, **v) for f, v in s["peak_scaling"].items()])
dump("scaling", sc, base)
df = pd.read_csv("results.csv"); bd = df[(df.family=="banded")&(df.n>=100)]
bdp = pd.read_csv("banded_dp.csv")
su = pd.read_csv("sat_vs_unsat.csv").set_index("n")
M = [("instances", s["n_instances"]), ("timeouts", s["timeouts"]), ("sat", s["sat_total"]), ("unsat", s["unsat_total"]),
     ("alpha_c_uniform_150", t[(t.family=="uniform")&(t.n==150)].alpha_c.iloc[0]),
     ("alpha_c_uniform_12", t[(t.family=="uniform")&(t.n==12)].alpha_c.iloc[0]),
     ("doubling_uniform", s["peak_scaling"]["uniform"]["doubling_every_vars"]),
     ("peak_mean_uniform_150", t[(t.family=="uniform")&(t.n==150)].peak_mean_conf.iloc[0]),
     ("peak_mean_planted_150", t[(t.family=="planted")&(t.n==150)].peak_mean_conf.iloc[0]),
     ("peak_mean_powerlaw_150", t[(t.family=="powerlaw")&(t.n==150)].peak_mean_conf.iloc[0]),
     ("tw_ub_exact_frac", s["tw_heuristic_check"]["ub_exact_frac"]),
     ("tw_checked", s["tw_heuristic_check"]["instances"]),
     ("rho_tw_uniform", s["effort_vs_twub_n100_by_family"]["uniform"]["spearman"]),
     ("rho_tw_pooled", s["effort_vs_twub_n100"]["spearman"]),
     ("rho_count", s["effort_vs_count_small_sat"]["spearman"]),
     ("rho_backbone", s["effort_vs_backbone_small_sat"]["spearman"]),
     ("banded_tail_frac", float((bd.conflicts > 1000).mean())),
     ("banded_worst_conf", int(bdp.dpll_conflicts.max())),
     ("banded_worst_dpll_secs", float(bdp.dpll_secs.max())),
     ("banded_max_dp_secs", float(bdp.dp_secs.max())),
     ("unsat_med_150", su.loc[150, "unsat_med"]), ("sat_med_150", su.loc[150, "sat_med"]),
     ("uniform_max_conf", int(df[df.family=="uniform"].conflicts.max()))]
dump("summary", pd.DataFrame([dict(metric=k, value=clean(v)) for k, v in M]), code("analyze.py","export.py","banddp.py"))
