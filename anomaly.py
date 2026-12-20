"""Search for structures where learned clauses stay boundary-sized but learning doesn't help.

Modes:
  base   - plain DPLL (Probe in shadow mode: also measures distinct nogoods, sizes, spans)
  learn  - learned clauses kept, propagate only when a later assignment touches them (as in reentry.py)
  learn2 - learned clauses kept AND checked at every node, so a clause that became unit after a
           backtrack forces its literal immediately (closer to watched-literal CDCL propagation)
"""
import random, time, sys
import pandas as pd
from reentry import Probe, instance
from satlab import count_models


class Probe2(Probe):
    """learn mode + eager check of learned clauses at each node."""
    def _learned_unit(self):
        for ci in range(self.m0, len(self.cl)):
            if self.nsat[ci]:
                continue
            free = len(self.cl[ci]) - self.nfalse[ci]
            if free == 0:
                return ("conf", ci)
            if free == 1:
                for l in self.cl[ci]:
                    if self.val[abs(l) - 1] == 0:
                        return ("unit", ci, l)
        return None

    def _search(self):
        if self.decisions > self.node_limit:
            raise TimeoutError
        mark0 = len(self.trail)
        while True:                               # exhaust learned-clause units first
            u = self._learned_unit()
            if u is None:
                break
            if u[0] == "conf":
                self.conflicts += 1; self.ng_uses[u[1] - self.m0] += 1
                self._undo_to(mark0); return False
            self.ng_uses[u[1] - self.m0] += 1
            conf = self._propagate(u[2], u[1])
            if conf is not None:
                self.conflicts += 1; self._record(conf)
                self._undo_to(mark0); return False
        lit = self._choose()
        if lit == 0:
            return True
        self.decisions += 1
        for l in (lit, -lit):
            mark = len(self.trail)
            conf = self._propagate(l, None)
            if conf is not None:
                self.conflicts += 1; self._record(conf)
            elif self._search():
                return True
            self._undo_to(mark)
        self._undo_to(mark0)
        return False


def xor_clauses(vs, parity):
    """CNF for XOR(vs) == parity: forbid every assignment with the wrong parity."""
    out = []
    k = len(vs)
    for mask in range(1 << k):
        bits = [(mask >> i) & 1 for i in range(k)]
        if sum(bits) % 2 != parity:  # this assignment violates; forbid it
            out.append(tuple((v + 1) if b == 0 else -(v + 1) for v, b in zip(vs, bits)))
    return out


def tseitin_grid(w, L, rng):
    """Tseitin formula on a w x L grid (treewidth ~ w). Odd total charge -> UNSAT.
    Variables are edges, numbered column by column so the band structure follows the length."""
    eid = {}
    def e(a, b):
        key = (min(a, b), max(a, b))
        if key not in eid:
            eid[key] = len(eid)
        return eid[key]
    node = lambda r, c: c * w + r
    edges_at = {node(r, c): [] for c in range(L) for r in range(w)}
    for c in range(L):
        for r in range(w):
            u = node(r, c)
            if r + 1 < w:
                x = e(u, node(r + 1, c)); edges_at[u].append(x); edges_at[node(r + 1, c)].append(x)
            if c + 1 < L:
                x = e(u, node(r, c + 1)); edges_at[u].append(x); edges_at[node(r, c + 1)].append(x)
    charges = [rng.randrange(2) for _ in edges_at]
    if sum(charges) % 2 == 0:
        charges[rng.randrange(len(charges))] ^= 1
    cls = []
    for u, es in edges_at.items():
        cls += xor_clauses(es, charges[u])
    return len(eid), cls


def stats(p):
    s = pd.Series(p.sizes) if p.sizes else pd.Series([0])
    sp = pd.Series(p.spans) if p.spans else pd.Series([0])
    return float(s.median()), float(sp.median())


def run_one(label, n, cl, limit=2_000_000):
    out = dict(family=label, n=n, clauses=len(cl))
    for mode, cls_ in (("base", Probe), ("learn", Probe), ("learn2", Probe2)):
        p = cls_(n, cl, "shadow" if mode == "base" else "learn", node_limit=limit)
        t = time.perf_counter(); p.solve(); dt = time.perf_counter() - t
        out[f"{mode}_conf"] = p.conflicts if not p.to else None
        out[f"{mode}_secs"] = round(dt, 2)
        if mode == "base":
            out["sat"] = p.sat
            out["distinct"] = len(p.ng)
            out["preventable_frac"] = round(p.preventable / max(1, p.conflicts), 3)
            out["med_size"], out["med_span"] = stats(p)
        if mode == "learn2":
            out["learn2_med_size"], out["learn2_med_span"] = stats(p)
            out["learn2_clauses"] = len(p.ng)
    return out


if __name__ == "__main__":
    which = sys.argv[1]
    rows = []
    if which == "check":
        rng = random.Random(11); bad = 0
        for _ in range(120):
            n = rng.choice([10, 14]); fam = rng.choice(["uniform", "banded"])
            from satlab import GENERATORS
            cl = GENERATORS[fam](n, round(rng.choice([3.5, 4.3, 5]) * n), rng)
            p = Probe2(n, cl, "learn")
            bad += p.solve() != (count_models(n, cl) > 0)
        for w, L in [(2, 4), (3, 3), (2, 6)]:
            n, cl = tseitin_grid(w, L, random.Random(w * 100 + L))
            bad += Probe2(n, cl, "learn").solve() is not False
            bad += count_models(n, cl) != 0 if n <= 20 else 0
        print("mismatches", bad)
    elif which == "banded":
        df = pd.read_csv("reentry.csv"); df = df[df.family == "banded"]
        for _, r in df.iterrows():
            cl = instance("banded", int(r.n), float(r.alpha), int(r.rep))
            rows.append(run_one("banded", int(r.n), cl)); print(rows[-1], flush=True)
        pd.DataFrame(rows).to_csv("anomaly_banded.csv", index=False)
    elif which == "tseitin":
        for w in (2, 3, 4, 5):
            for L in (6, 10, 14, 18, 24, 30):
                for rep in range(3):
                    n, cl = tseitin_grid(w, L, random.Random(1000 * w + 10 * L + rep))
                    if n > 400:
                        continue
                    r = run_one(f"tseitin_w{w}", n, cl, limit=400_000); r.update(w=w, L=L, rep=rep)
                    rows.append(r); print(r, flush=True)
        pd.DataFrame(rows).to_csv("anomaly_tseitin.csv", index=False)
