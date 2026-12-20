"""Do DPLL's conflicts in the banded tail re-enter assignments an earlier conflict already ruled out?

mode="shadow": unmodified DPLL search. At each conflict, resolve the conflict clause back through
  propagation reasons until only decision literals remain (a learned clause implied by the formula).
  Store it as a shadow clause that never propagates. A conflict counts as "preventable" if, when it
  happens, some earlier shadow clause is already fully falsified by the current assignment, meaning
  the search is inside a region an earlier conflict had already ruled out.
mode="learn": the same learned clauses are added and used for unit propagation (chronological
  backtracking kept, so the only change is remembering).
"""
import sys, time, random, json
import pandas as pd
from satlab import GENERATORS
from run import seed_of


class Probe:
    def __init__(self, n, clauses, mode, node_limit=3_000_000):
        self.n, self.mode = n, mode
        self.cl = [tuple(c) for c in clauses]
        self.m0 = len(clauses)
        self.occ = [[] for _ in range(2 * n)]
        for ci, c in enumerate(self.cl):
            for l in c:
                self.occ[self.li(l)].append(ci)
        self.nsat = [0] * self.m0
        self.nfalse = [0] * self.m0
        self.val = [0] * n
        self.reason = [None] * n
        self.trail = []
        self.decisions = self.conflicts = 0
        self.node_limit = node_limit
        # learned / shadow store
        self.seen = {}                      # frozenset(nogood) -> id
        self.ng = []                        # list of tuples
        self.ng_occF = [[] for _ in range(2 * n)]  # literal-index -> shadow ids containing that literal
        self.ng_nf = []
        self.ng_full = 0
        self.ng_uses = []
        self.preventable = 0
        self.repeat = 0
        self.sizes, self.spans = [], []

    @staticmethod
    def li(l):
        return 2 * (abs(l) - 1) + (1 if l < 0 else 0)

    def _set(self, lit, reason):
        v = abs(lit) - 1
        self.val[v] = 1 if lit > 0 else -1
        self.reason[v] = reason
        self.trail.append(lit)
        for ci in self.occ[self.li(lit)]:
            self.nsat[ci] += 1
        if self.mode == "shadow":
            for k in self.ng_occF[self.li(-lit)]:
                self.ng_nf[k] += 1
                if self.ng_nf[k] == len(self.ng[k]):
                    self.ng_full += 1
        units, conf = [], None
        for ci in self.occ[self.li(-lit)]:
            self.nfalse[ci] += 1
            if self.nsat[ci] == 0 and conf is None:
                k = len(self.cl[ci]) - self.nfalse[ci]
                if k == 0:
                    conf = ci
                elif k == 1:
                    for l in self.cl[ci]:
                        if self.val[abs(l) - 1] == 0:
                            units.append((l, ci)); break
        return units, conf

    def _undo_to(self, mark):
        while len(self.trail) > mark:
            lit = self.trail.pop()
            v = abs(lit) - 1
            self.val[v] = 0; self.reason[v] = None
            for ci in self.occ[self.li(lit)]:
                self.nsat[ci] -= 1
            for ci in self.occ[self.li(-lit)]:
                self.nfalse[ci] -= 1
            if self.mode == "shadow":
                for k in self.ng_occF[self.li(-lit)]:
                    if self.ng_nf[k] == len(self.ng[k]):
                        self.ng_full -= 1
                    self.ng_nf[k] -= 1

    def _propagate(self, lit, reason):
        q = [(lit, reason)]
        while q:
            l, r = q.pop()
            vv = self.val[abs(l) - 1]
            if vv != 0:
                if (vv > 0) != (l > 0):
                    return r          # the clause that wanted l is now fully false
                continue
            if r is not None and r >= self.m0:
                self.ng_uses[r - self.m0] += 1
            units, conf = self._set(l, r)
            if conf is not None:
                return conf
            q.extend(units)
        return None

    def _nogood(self, conf_ci):
        """Resolve the conflict clause back to decision literals only."""
        lits = set(self.cl[conf_ci]); done = set()
        stack = [l for l in lits if self.reason[abs(l) - 1] is not None]
        while stack:
            l = stack.pop()
            v = abs(l) - 1
            if l not in lits or v in done or self.reason[v] is None:
                continue
            done.add(v); lits.discard(l)
            for x in self.cl[self.reason[v]]:
                if abs(x) - 1 != v and x not in lits:
                    lits.add(x)
                    if self.reason[abs(x) - 1] is not None:
                        stack.append(x)
        return tuple(sorted(lits))

    def _record(self, conf_ci):
        if conf_ci >= self.m0:
            self.ng_uses[conf_ci - self.m0] += 1
        if self.mode == "shadow" and self.ng_full > 0:
            self.preventable += 1
        ng = self._nogood(conf_ci)
        key = frozenset(ng)
        if key in self.seen:
            self.repeat += 1
            return
        k = len(self.ng); self.seen[key] = k; self.ng.append(ng)
        self.sizes.append(len(ng))
        vs = [abs(l) for l in ng]; self.spans.append(max(vs) - min(vs) if vs else 0)
        if self.mode == "shadow":
            for l in ng:
                self.ng_occF[self.li(l)].append(k)
            self.ng_nf.append(len(ng)); self.ng_full += 1  # all its literals are false right now
        else:
            ci = len(self.cl); self.cl.append(ng); self.ng_uses.append(0)
            nf = ns = 0
            for l in ng:
                self.occ[self.li(l)].append(ci)
                vv = self.val[abs(l) - 1]
                if vv != 0:
                    if (vv > 0) == (l > 0): ns += 1
                    else: nf += 1
            self.nsat.append(ns); self.nfalse.append(nf)

    def _choose(self):
        score = {}; open_ = False
        for ci in range(self.m0):
            if self.nsat[ci]: continue
            open_ = True
            w = 2.0 ** (-(len(self.cl[ci]) - self.nfalse[ci]))
            for l in self.cl[ci]:
                if self.val[abs(l) - 1] == 0:
                    score[l] = score.get(l, 0.0) + w
        if not open_:
            return 0
        best, bl = -1, 0
        for v in range(1, self.n + 1):
            s = score.get(v, 0.0) + score.get(-v, 0.0)
            if s > best:
                best, bl = s, (v if score.get(v, 0.0) >= score.get(-v, 0.0) else -v)
        return bl

    def _search(self):
        if self.decisions > self.node_limit:
            raise TimeoutError
        lit = self._choose()
        if lit == 0:
            return True
        self.decisions += 1
        for l in (lit, -lit):
            mark = len(self.trail)
            conf = self._propagate(l, None)
            if conf is not None:
                self.conflicts += 1
                self._record(conf)
            elif self._search():
                return True
            self._undo_to(mark)
        return False

    def solve(self):
        t = time.perf_counter(); sys.setrecursionlimit(10000)
        try:
            self.sat = self._search(); self.to = False
        except TimeoutError:
            self.sat, self.to = None, True
        self.secs = time.perf_counter() - t
        return self.sat


def instance(fam, n, alpha, rep):
    rng = random.Random(seed_of(fam, n, alpha, rep))
    return GENERATORS[fam](n, round(alpha * n), rng)


if __name__ == "__main__":
    df = pd.read_csv("results.csv")
    picks = df[(df.family == "banded") & (df.conflicts > 1000)].sort_values("conflicts", ascending=False)
    ctrl = df[(df.family == "uniform") & (df.n == 150)].sort_values("conflicts", ascending=False).head(5)
    rows = []
    for _, r in pd.concat([picks, ctrl]).iterrows():
        cl = instance(r.family, int(r.n), float(r.alpha), int(r.rep))
        sh = Probe(int(r.n), cl, "shadow"); sh.solve()
        ln = Probe(int(r.n), cl, "learn"); ln.solve()
        assert sh.sat == bool(r.sat) and ln.sat == bool(r.sat) and sh.conflicts == int(r.conflicts)
        uses = sorted(ln.ng_uses, reverse=True)
        rows.append(dict(family=r.family, n=int(r.n), alpha=r.alpha, rep=int(r.rep), sat=bool(r.sat),
                         conflicts=sh.conflicts, distinct_nogoods=len(sh.ng), repeats=sh.repeat,
                         preventable=sh.preventable, preventable_frac=sh.preventable / sh.conflicts,
                         med_size=float(pd.Series(sh.sizes).median()), med_span=float(pd.Series(sh.spans).median()),
                         learn_conflicts=ln.conflicts, learn_secs=round(ln.secs, 2), base_secs=round(float(r.secs), 2),
                         learn_clauses=len(ln.ng), top_clause_uses=uses[0] if uses else 0,
                         reused_clauses=sum(u > 0 for u in uses)))
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv("reentry.csv", index=False)
