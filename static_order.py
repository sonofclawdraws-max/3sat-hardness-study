"""Follow-up 4: plain DPLL (unit propagation, chronological backtracking, no learning) with a
static left-to-right variable order x1..xn, positive value first, on the 55 banded tail
instances (JW-DPLL conflicts > 1000). Same solver as satlab.DPLL except the branching rule.
Limit 400,000 decisions per instance."""
import random, time, pandas as pd
from multiprocessing import Pool
from satlab import DPLL, GENERATORS
from run import seed_of
class StaticDPLL(DPLL):
    def _choose(self):
        for v in range(self.n):
            if self.val[v] == 0:
                return v + 1
        return 0
def job(r):
    n, a, rep = int(r["n"]), float(r["alpha"]), int(r["rep"])
    cl = GENERATORS["banded"](n, round(a * n), random.Random(seed_of("banded", n, a, rep)))
    s = StaticDPLL(n, cl, node_limit=400_000)
    try:
        sat = s.solve(); assert sat == (str(r["sat"]) == "True"); res = s.conflicts; to = False
    except TimeoutError:
        res, to = s.conflicts, True
    return dict(n=n, alpha=a, rep=rep, sat=r["sat"], jw_dpll=int(r["conflicts"]), static=res, static_timeout=to,
                minisat=int(r["minisat_conflicts"]), cadical=int(r["cadical_conflicts"]))
if __name__ == "__main__":
    d = pd.read_csv("results.csv"); c = pd.read_csv("cdcl_results.csv"); k = ["family", "n", "alpha", "rep"]
    t = d[(d.family == "banded") & (d.conflicts > 1000)].merge(c[k + ["minisat_conflicts", "cadical_conflicts"]], on=k)
    with Pool(2) as p: rows = p.map(job, t.to_dict("records"))
    o = pd.DataFrame(rows).sort_values("jw_dpll", ascending=False); o.to_csv("static_order.csv", index=False)
    print(o.to_string(index=False))
    for s in ["True", "False"]:
        g = o[o.sat.astype(str) == s]
        print(f"\nsat={s}: n={len(g)} jw_total={g.jw_dpll.sum()} static_total={g.static.sum()} timeouts={g.static_timeout.sum()} static_better={(g.static < g.jw_dpll).sum()} static_median={g.static.median()} jw_median={g.jw_dpll.median()}")
