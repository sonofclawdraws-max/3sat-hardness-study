"""Follow-up 5: conflict-directed backjumping (CBJ) WITHOUT clause learning.

Same solver as satlab.DPLL (unit propagation, two-sided Jeroslow-Wang branching, same
conflict counting) plus one change: every assigned literal carries the set of decision
levels it depends on (a bitmask). A conflict's level set is the union over the falsified
clause. When a branch fails and its conflict set does not include the current decision,
the solver skips the other value and jumps straight back (non-chronological backtracking).
Nothing is remembered after the jump: no learned clauses.

Splits the DPLL -> CDCL gap on the banded tail into a backjumping part and a learning part.
"""
import random, sys, time
from multiprocessing import Pool
import pandas as pd
from satlab import DPLL, GENERATORS
from run import seed_of

class CBJ(DPLL):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.dep = [0] * self.n
        self.backjumps = 0

    def _set2(self, lit, depmask):
        """Assign lit with dependency mask; return (units, conflict_mask). units = [(lit, clause)]."""
        v = abs(lit) - 1
        self.val[v] = 1 if lit > 0 else -1
        self.dep[v] = depmask
        self.trail.append(lit)
        self.props += 1
        for ci in self.occ[self._li(lit)]:
            self.nsat[ci] += 1
        units, conf = [], None
        for ci in self.occ[self._li(-lit)]:
            self.nfalse[ci] += 1
            if self.nsat[ci] == 0 and conf is None:
                k = len(self.cl[ci]) - self.nfalse[ci]
                if k == 0:
                    m = 0
                    for l in self.cl[ci]:
                        m |= self.dep[abs(l) - 1]
                    conf = m
                elif k == 1:
                    for l in self.cl[ci]:
                        if self.val[abs(l) - 1] == 0:
                            units.append((l, ci)); break
        return units, conf

    def _prop2(self, lit, depmask):
        """Returns (ok, conflict_mask)."""
        q = [(lit, depmask, None)]
        while q:
            l, dm, ci = q.pop()
            v = abs(l) - 1
            if ci is not None:  # implied: dependency = union over the other (false) literals
                dm = 0
                for x in self.cl[ci]:
                    if abs(x) - 1 != v:
                        dm |= self.dep[abs(x) - 1]
            vv = self.val[v]
            if vv != 0:
                if (vv > 0) != (l > 0):
                    return False, dm | self.dep[v]
                continue
            units, conf = self._set2(l, dm)
            if conf is not None:
                return False, conf
            q.extend((u, 0, c) for u, c in units)
        return True, 0

    def _search_cbj(self, level):
        if self.decisions > self.node_limit:
            raise TimeoutError
        lit = self._choose()
        if lit == 0:
            self.model = list(self.val)
            return True, 0
        d = level + 1
        bit = 1 << d
        self.decisions += 1
        masks = 0
        for i, l in enumerate((lit, -lit)):
            mark = len(self.trail)
            ok, cm = self._prop2(l, bit)
            if not ok:
                self.conflicts += 1
            else:
                sat, cm = self._search_cbj(d)
                if sat:
                    return True, 0
            self._undo_to(mark)
            masks |= cm
            if not (cm & bit):          # this level played no part in the failure: jump back
                if i == 0:
                    self.backjumps += 1
                return False, cm
        return False, masks & ~bit

    def solve(self):
        sys.setrecursionlimit(10000)
        sat, _ = self._search_cbj(0)
        return sat

def job(r):
    fam, n, a, rep = r["family"], int(r["n"]), float(r["alpha"]), int(r["rep"])
    cl = GENERATORS[fam](n, round(a * n), random.Random(seed_of(fam, n, a, rep)))
    s = CBJ(n, cl, node_limit=3_000_000)
    t = time.perf_counter()
    try:
        sat = s.solve(); to = False
        assert sat == (str(r["sat"]) == "True"), ("answer mismatch", fam, n, a, rep)
    except TimeoutError:
        to = True
    return dict(family=fam, n=n, alpha=a, rep=rep, sat=r["sat"], dpll=int(r["conflicts"]), cbj=s.conflicts,
                cbj_timeout=to, cbj_backjumps=s.backjumps, minisat=int(r["minisat_conflicts"]),
                cadical=int(r["cadical_conflicts"]), cbj_secs=round(time.perf_counter() - t, 2))

if __name__ == "__main__":
    d = pd.read_csv("results.csv"); c = pd.read_csv("cdcl_results.csv"); k = ["family", "n", "alpha", "rep"]
    m = d.merge(c[k + ["minisat_conflicts", "cadical_conflicts"]], on=k)
    tail = m[(m.family == "banded") & (m.conflicts > 1000)]
    ctrl = m[(m.family == "uniform") & (m.n == 150)].nlargest(10, "conflicts")   # hardest uniform as control
    mod = m[(m.family == "modular") & (m.conflicts > 1000)]                       # modular tail
    rows = tail.to_dict("records") + ctrl.to_dict("records") + mod.to_dict("records")
    with Pool(2) as p:
        out = pd.DataFrame(p.map(job, rows))
    out.to_csv("cbj_results.csv", index=False)
    print(out.sort_values("dpll", ascending=False).to_string(index=False))
