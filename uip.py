"""1UIP learning (stop resolving at the first unique implication point of the conflict level),
kept clauses checked at every node. Compare with all-decision learning on Tseitin grids and banded tail."""
import sys, time, random, pandas as pd
from anomaly import Probe2, tseitin_grid, Probe
from satlab import count_models, GENERATORS

class UIP(Probe2):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.lvl = [0] * self.n; self.pos = [0] * self.n; self.depth = 0
    def _set(self, lit, reason):
        v = abs(lit) - 1; self.lvl[v] = self.depth; self.pos[v] = len(self.trail)
        return super()._set(lit, reason)
    def _nogood(self, conf_ci):
        D = self.depth; lits = set(self.cl[conf_ci])
        while True:
            cur = [l for l in lits if self.lvl[abs(l) - 1] == D and self.val[abs(l) - 1] != 0]
            if len(cur) <= 1: break
            l = max(cur, key=lambda x: self.pos[abs(x) - 1]); v = abs(l) - 1
            r = self.reason[v]
            if r is None: break
            lits.discard(l)
            for x in self.cl[r]:
                if abs(x) - 1 != v: lits.add(x)
        return tuple(sorted(lits))
    def _search(self):
        if self.decisions > self.node_limit: raise TimeoutError
        d = self.depth; mark0 = len(self.trail)
        while True:
            u = self._learned_unit()
            if u is None: break
            if u[0] == "conf":
                self.conflicts += 1; self.ng_uses[u[1] - self.m0] += 1; self._undo_to(mark0); return False
            self.ng_uses[u[1] - self.m0] += 1
            conf = self._propagate(u[2], u[1])
            if conf is not None:
                self.conflicts += 1; self._record(conf); self._undo_to(mark0); return False
        lit = self._choose()
        if lit == 0: return True
        self.decisions += 1
        for l in (lit, -lit):
            mark = len(self.trail); self.depth = d + 1
            conf = self._propagate(l, None)
            if conf is not None:
                self.conflicts += 1; self._record(conf)
            elif self._search():
                return True
            self._undo_to(mark); self.depth = d
        self._undo_to(mark0); return False

def med(x): return float(pd.Series(x).median()) if x else 0.0

if __name__ == "__main__":
    if sys.argv[1] == "check":
        rng = random.Random(21); bad = 0
        for _ in range(150):
            n = rng.choice([10, 14]); fam = rng.choice(["uniform", "banded", "modular"])
            cl = GENERATORS[fam](n, round(rng.choice([3.5, 4.3, 5, 6]) * n), rng)
            bad += UIP(n, cl, "learn").solve() != (count_models(n, cl) > 0)
        for w, L in [(2, 4), (3, 3), (2, 6), (3, 5)]:
            n, cl = tseitin_grid(w, L, random.Random(w * 7 + L)); bad += UIP(n, cl, "learn").solve() is not False
        print("mismatches", bad); sys.exit()
    rows = []
    for w in (2, 3, 4):
        for L in (6, 10, 14, 20, 30, 45, 60):
            for rep in range(2):
                n, cl = tseitin_grid(w, L, random.Random(1000 * w + 10 * L + rep))
                r = dict(w=w, L=L, n=n, rep=rep)
                for name, cls, lim in (("dec", Probe2, 60_000), ("uip", UIP, 200_000)):
                    p = cls(n, cl, "learn", node_limit=lim); t = time.perf_counter(); p.solve()
                    r[f"{name}_conf"] = None if p.to else p.conflicts
                    r[f"{name}_secs"] = round(time.perf_counter() - t, 2)
                    r[f"{name}_size"] = med(p.sizes); r[f"{name}_span"] = med(p.spans)
                    r[f"{name}_clauses"] = len(p.ng)
                    r[f"{name}_reused"] = sum(u > 0 for u in p.ng_uses)
                rows.append(r); print(r, flush=True)
                if r["uip_conf"] is None: break
    pd.DataFrame(rows).to_csv("uip_tseitin.csv", index=False)
