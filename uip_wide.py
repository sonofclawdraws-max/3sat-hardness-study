import time, random, pandas as pd
from uip import UIP, med
from anomaly import tseitin_grid
rows = []
for w in (2, 3, 4, 5, 6):
    for L in (10, 20, 40, 60):
        n, cl = tseitin_grid(w, L, random.Random(1000 * w + 10 * L))
        p = UIP(n, cl, "learn", node_limit=300_000); t = time.perf_counter(); p.solve()
        rows.append(dict(w=w, L=L, n=n, conflicts=None if p.to else p.conflicts, secs=round(time.perf_counter() - t, 2),
                         med_size=med(p.sizes), max_size=max(p.sizes) if p.sizes else 0, med_span=med(p.spans),
                         clauses=len(p.ng), reused_frac=round(sum(u > 0 for u in p.ng_uses) / max(1, len(p.ng)), 2)))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv("uip_wide.csv", index=False)
