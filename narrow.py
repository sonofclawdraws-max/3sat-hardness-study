"""Narrow the headline contradiction: minimal and smallest unsatisfiable rule sets."""
import random, time
from pysat.formula import CNF, WCNF
from pysat.examples.musx import MUSX
from pysat.examples.optux import OptUx
from pysat.solvers import Solver
from satlab import GENERATORS
from run import seed_of
cl = GENERATORS["banded"](150, 525, random.Random(seed_of("banded", 150, 3.5, 25)))
core = [[int(x) for x in l.split() if x != "0"] for l in open("core.cnf") if l.strip() and not l.startswith(("p", "c"))]
w = WCNF()
for c in core: w.append(c, weight=1)
t = time.time(); mus = MUSX(w, verbosity=0).compute(); print("minimal (deletion) MUS:", len(mus), "rules", round(time.time() - t, 1), "s")
t = time.time()
with OptUx(w) as o: smus = o.compute()
print("smallest MUS:", len(smus), "rules", round(time.time() - t, 1), "s")
S = [core[i - 1] for i in smus]
vs = sorted({abs(l) for c in S for l in c})
print("switches involved:", len(vs), vs)
with Solver(name="cadical195", bootstrap_with=S) as s: print("smallest set alone satisfiable?", s.solve())
for i in range(len(S)):
    with Solver(name="cadical195", bootstrap_with=S[:i] + S[i + 1:]) as s: assert s.solve(), "not minimal"
print("removing any one rule makes it solvable: True")
# index of these rules in the original 525
idx = [cl.index(c) + 1 if c in cl else None for c in [tuple(c) for c in S]]
print("rule numbers in the original puzzle:", idx)
for c in sorted(S, key=lambda c: min(abs(l) for l in c)):
    print("  " + " OR ".join(("NOT " if l < 0 else "") + f"x{abs(l)}" for l in c))
open("smallest_core.cnf", "w").write(f"p cnf 150 {len(S)}\n" + "".join(" ".join(map(str, c)) + " 0\n" for c in S))
