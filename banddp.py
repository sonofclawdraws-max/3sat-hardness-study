"""Exact #SAT for banded instances via DP over a sliding window (treewidth-style), O(n * 2^(w+1))."""
import random, time, pandas as pd
from satlab import GENERATORS, DPLL
from run import seed_of
def band_count(n, clauses, w=6):
    by_max = {}
    for c in clauses:
        by_max.setdefault(max(abs(l)-1 for l in c), []).append(c)
    # state: dict assignment-bits of variables (v-w..v) -> count; bit k = value of var v-k
    states = {0: 1, 1: 1}  # var 0
    def ok(c, v, s):
        return any(((s >> (v - (abs(l)-1))) & 1) == (l > 0) for l in c)
    for c in by_max.get(0, []):
        states = {s: k for s, k in states.items() if ok(c, 0, s)}
    mask = (1 << (w + 1)) - 1
    for v in range(1, n):
        new = {}
        for s, k in states.items():
            for b in (0, 1):
                t = ((s << 1) | b) & mask
                new[t] = new.get(t, 0) + k
        for c in by_max.get(v, []):
            new = {s: k for s, k in new.items() if ok(c, v, s)}
        states = new
    return sum(states.values())
rows = []
df = pd.read_csv("results.csv")
worst = df[(df.family == "banded")].sort_values("conflicts", ascending=False).head(8)
for _, r in worst.iterrows():
    rng = random.Random(seed_of("banded", int(r.n), float(r.alpha), int(r.rep)))
    cl = GENERATORS["banded"](int(r.n), round(r.alpha * r.n), rng)
    t = time.perf_counter(); cnt = band_count(int(r.n), cl); dt = time.perf_counter() - t
    assert (cnt > 0) == bool(r.sat)
    rows.append(dict(n=int(r.n), alpha=r.alpha, sat=r.sat, dpll_conflicts=int(r.conflicts), dpll_secs=round(r.secs, 2), dp_secs=round(dt, 4), model_count=cnt))
# sanity vs brute force on small banded
from satlab import count_models
rng = random.Random(5)
for _ in range(200):
    n = rng.choice([10, 14, 18]); cl = GENERATORS["banded"](n, round(rng.choice([2, 3, 4, 5]) * n), rng)
    assert band_count(n, cl) == count_models(n, cl)
out = pd.DataFrame(rows); print(out.to_string()); out.to_csv("banded_dp.csv", index=False)
print("DP matches brute force on 200 small banded instances")
