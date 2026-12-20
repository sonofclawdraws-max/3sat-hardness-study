"""Independent check of the headline instance (banded, n=150, alpha=3.5, rep 25).

Run from a fresh clone:  python3 verify_headline.py
1. Regenerates the instance from its seed and writes it as a standard DIMACS file
   (anyone can feed this file to any SAT solver).
2. Reruns the original plain DPLL and the backjumping solver and reports their conflict counts.
3. Asks four independent solvers (MiniSat, Glucose, Lingeling, CaDiCaL) for the answer.
4. Gets an UNSAT proof (DRUP) from Glucose and checks every proof step with a small,
   separate reverse-unit-propagation checker written here. If the checker accepts,
   the instance has no solution, independent of any solver's correctness.
"""
import hashlib, random, sys
from pysat.solvers import Solver
from satlab import DPLL, GENERATORS
from run import seed_of
from cbj import CBJ

FAM, N, ALPHA, REP = "banded", 150, 3.5, 25
cl = GENERATORS[FAM](N, round(ALPHA * N), random.Random(seed_of(FAM, N, ALPHA, REP)))
dimacs = f"p cnf {N} {len(cl)}\n" + "".join(" ".join(map(str, c)) + " 0\n" for c in cl)
open("headline_instance.cnf", "w").write(dimacs)
print("instance: %d variables, %d clauses, sha256 %s" % (N, len(cl), hashlib.sha256(dimacs.encode()).hexdigest()))

d = DPLL(N, cl, node_limit=3_000_000); r1 = d.solve()
b = CBJ(N, cl, node_limit=3_000_000); r2 = b.solve()
print(f"plain DPLL:        {'SAT' if r1 else 'UNSAT'}, {d.conflicts:,} conflicts")
print(f"DPLL + backjumping: {'SAT' if r2 else 'UNSAT'}, {b.conflicts:,} conflicts")

for name in ["minisat22", "glucose4", "lingeling", "cadical195"]:
    with Solver(name=name, bootstrap_with=[list(c) for c in cl]) as s:
        print(f"{name:11s}: {'SAT' if s.solve() else 'UNSAT'}, {s.accum_stats().get('conflicts', '?')} conflicts")

# --- proof ---
with Solver(name="glucose4", bootstrap_with=[list(c) for c in cl], with_proof=True) as s:
    assert not s.solve()
    proof = s.get_proof()

def rup(clauses, lemma):
    """True if asserting the negation of lemma and unit-propagating over clauses gives a conflict."""
    val = {}
    for l in lemma:
        if val.get(-l): return True
        val[-l] = True
    changed = True
    while changed:
        changed = False
        for c in clauses:
            free = None; nfree = 0; sat = False
            for l in c:
                if val.get(l): sat = True; break
                if not val.get(-l):
                    nfree += 1; free = l
                    if nfree > 1: break
            if sat or nfree > 1: continue
            if nfree == 0: return True
            val[free] = True; changed = True
    return False

db = [list(c) for c in cl]
steps = 0; empty = False
for line in proof:
    t = line.split()
    if not t or t[0] == "d":      # deletions are skipped: keeping extra implied clauses is still sound
        continue
    lemma = [int(x) for x in t if x != "0"]
    if not rup(db, lemma):
        print("PROOF CHECK FAILED at step", steps); sys.exit(1)
    steps += 1
    if not lemma: empty = True; break
    db.append(lemma)
print(f"UNSAT proof: {steps} steps, every step checked, ends in empty clause: {empty}")
print("VERIFIED: this instance has no solution." if empty else "proof incomplete")
