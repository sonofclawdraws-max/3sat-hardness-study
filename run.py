import sys, random, time, csv, hashlib
from multiprocessing import Pool
import networkx as nx
from satlab import *

ALPHAS = [2.0, 3.0, 3.5, 3.8, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.7, 5.0, 5.5, 6.0, 7.0]
FAMS = list(GENERATORS)

def seed_of(*a):
    return int(hashlib.sha256(repr(a).encode()).hexdigest()[:12], 16)

def job(args):
    block, fam, n, alpha, rep, do_tw, do_count = args
    rng = random.Random(seed_of(fam, n, alpha, rep))
    m = round(alpha * n)
    cl = GENERATORS[fam](n, m, rng)
    s = DPLL(n, cl, node_limit=3_000_000)
    try:
        sat = s.solve(); to = False
        if sat: assert check_model(cl, s.model)
    except TimeoutError:
        sat, to = None, True; s.time = float("nan")
    G = primal_graph(n, cl)
    degs = [d for _, d in G.degree()]
    row = dict(block=block, family=fam, n=n, alpha=alpha, m=m, rep=rep,
               sat=sat, timeout=to, decisions=s.decisions, conflicts=s.conflicts,
               props=s.props, secs=s.time,
               edges=G.number_of_edges(), max_deg=max(degs),
               components=nx.number_connected_components(G),
               tw_lb="", tw_ub="", tw_exact="", count="", backbone="")
    if do_tw:
        row["tw_lb"] = tw_lower_mmd_plus(G); row["tw_ub"] = tw_upper(G)
        if n <= 16:
            row["tw_exact"] = tw_exact(G)
    if do_count:
        c, bb = count_and_backbone(n, cl)
        assert (c > 0) == sat, "solver/count disagreement"
        row["count"] = c; row["backbone"] = "" if bb is None else bb
    return row

def jobs():
    J = []
    for fam in FAMS:
        for a in ALPHAS:
            for n in (12, 16, 20):                 # block S: exact counts, exact tw (n<=16)
                for r in range(40):
                    J.append(("S", fam, n, a, r, True, True))
            for n in (40, 60, 80, 100, 125, 150):  # block E: solver effort scaling
                R = 50 if n <= 100 else 30
                for r in range(R):
                    J.append(("E", fam, n, a, r, r < 12, False))
    # heavy jobs first for load balance
    J.sort(key=lambda j: -j[2] * (1 + (4.0 <= j[3] <= 4.7)))
    return J

if __name__ == "__main__":
    out = sys.argv[1]
    J = jobs(); print(len(J), "jobs", flush=True)
    t0 = time.time()
    with Pool(2) as p, open(out, "w", newline="") as f:
        w = None
        for i, row in enumerate(p.imap_unordered(job, J, chunksize=4)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(row)); w.writeheader()
            w.writerow(row)
            if i % 1000 == 0:
                print(i, round(time.time() - t0), flush=True); f.flush()
    print("done", round(time.time() - t0), flush=True)
