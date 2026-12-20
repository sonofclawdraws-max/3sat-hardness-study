"""Follow-up 3: rerun every instance from results.csv through real CDCL solvers.

Regenerates each instance from its deterministic seed (same as run.py), solves it with
MiniSat 2.2 (classic CDCL: 1UIP learning, backjumping, watched literals, restarts) and
CaDiCaL 1.9.5 (modern CDCL with inprocessing), checks the SAT/UNSAT answer against the
original DPLL result, and records conflicts and decisions.
Usage: python3 cdcl_run.py results.csv cdcl_results.csv
"""
import sys, random, time, csv
from multiprocessing import Pool
import pandas as pd
from pysat.solvers import Solver
from satlab import GENERATORS, check_model
from run import seed_of

SOLVERS = ["minisat22", "cadical195"]

def job(r):
    fam, n, alpha, rep = r["family"], int(r["n"]), float(r["alpha"]), int(r["rep"])
    rng = random.Random(seed_of(fam, n, alpha, rep))
    cl = GENERATORS[fam](n, round(alpha * n), rng)
    out = dict(family=fam, n=n, alpha=alpha, rep=rep, block=r["block"])
    sats = []
    for name in SOLVERS:
        t = time.perf_counter()
        with Solver(name=name, bootstrap_with=[list(c) for c in cl]) as s:
            sat = s.solve()
            st = s.accum_stats()
            if sat:
                m = s.get_model(); pos = set(l for l in m if l > 0)
                model = [(v + 1) in pos for v in range(n)]
                assert check_model(cl, model), (name, fam, n, alpha, rep)
        tag = name[:7]
        out[f"{tag}_conflicts"] = st.get("conflicts", 0)
        out[f"{tag}_decisions"] = st.get("decisions", 0)
        out[f"{tag}_secs"] = time.perf_counter() - t
        sats.append(sat)
    assert sats[0] == sats[1], ("solvers disagree", fam, n, alpha, rep)
    orig = r["sat"]
    out["sat"] = sats[0]
    out["agrees_with_dpll"] = str(orig) == str(sats[0])
    return out

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    rows = pd.read_csv(src).to_dict("records")
    print(len(rows), "instances", flush=True)
    t0 = time.time()
    with Pool(2) as p, open(dst, "w", newline="") as f:
        w = None
        for i, row in enumerate(p.imap_unordered(job, rows, chunksize=50)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(row)); w.writeheader()
            w.writerow(row)
            if i % 5000 == 0:
                print(i, round(time.time() - t0), flush=True)
    print("done", round(time.time() - t0), flush=True)
