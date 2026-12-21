# What makes a 3-SAT puzzle hard?

28,500 generated 3-SAT instances (random, planted, modular, banded, power-law), solved by a plain DPLL solver and by MiniSat and CaDiCaL. Every answer verified.

**Headline:** the hardest instance in the study was banded (treewidth 6, the simplest structure tested). Plain DPLL needed 228,533 conflicts. The same solver with conflict-directed backjumping and no learning needed 21; MiniSat 27, CaDiCaL 22. On banded instances, backjumping alone closes the gap; on modular ones, clause learning adds ~6× on top; on random 3-SAT near the threshold, nothing tested helps much.

- Slides: [`docs/presentation-v6.pdf`](docs/presentation-v6.pdf) (latest; earlier versions kept for history)
- Setup: `pip install -r requirements.txt`, then the commands under each follow-up below.

By Raymond Clawson ([@SonOfClawDraws](https://x.com/SonOfClawDraws)).

---


Run 2026-11-21/22. Generated satisfiable and unsatisfiable 3-SAT instances across variable counts, clause densities and constraint-graph structures. Measured exact solver effort, treewidth and (for small n) exact solution counts.


## Design
- Families: uniform random; planted (hidden satisfying assignment, always SAT); modular (4 communities, 90% of clauses inside one); banded (each clause inside a window of 7 consecutive variables, treewidth 6); power-law variable frequency (weight i^(-1/1.5)).
- Densities α ∈ {2, 3, 3.5, 3.8, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.7, 5, 5.5, 6, 7}; n ∈ {12, 16, 20, 40, 60, 80, 100, 125, 150}.
- 40 instances per cell for n ≤ 20, 50 for n 40–100, 30 for n 125–150. 28,500 instances total, deterministic seeds.
- Solver: pure-Python DPLL, unit propagation, two-sided Jeroslow–Wang branching, no clause learning. Effort = conflicts (dead-end branches). No timeouts at a 3M node limit.
- Validation: every SAT model checked; every n ≤ 20 instance cross-checked against an exhaustive count (0 mismatches).
- Treewidth of the primal graph: exact for n ≤ 16 (O*(2^n) elimination DP); MMD+ lower and min-fill/min-degree upper bounds otherwise (12 instances per cell for n ≥ 40). Upper bound matched exact on 98.5% of 6,000 small instances.
- Counts and backbone: exhaustive enumeration for n ≤ 20.

## Main results
- Uniform 50% crossover: α 4.78 at n=12 → 4.25 at n=150 (asymptotic ≈ 4.27). Effort peaks there; peak mean conflicts double every ~14.9 variables (R² 0.9995).
- Peak mean conflicts at n=150: uniform 2,726; planted 371; power-law 8. Power-law and banded thresholds fall with n (≈2.9 and ≈3.5 at n=150); modular ≈4.0–4.1.
- Near threshold, n=150 uniform: median 2,982 conflicts UNSAT vs 924 SAT.
- Treewidth doesn't predict DPLL effort: pooled rank correlation −0.11 at n=100 near the peak; +0.42 within uniform, mostly because both grow with α.
- Banded (treewidth 6) gave the single hardest instance: 228,533 conflicts (19.9 s) vs worst uniform 8,564. A width-6 sliding-window DP (banddp.py) solves and counts each of the 8 hardest in ≤ 8.7 ms; one with 202k conflicts has ~1.1×10^16 solutions.
- n ≤ 20 SAT instances near threshold: conflicts rank-correlate +0.42 with backbone size, −0.32 with log2(solution count).

## Follow-up: does the banded tail re-enter ruled-out regions? (reentry.py)
At each conflict, resolve back to decision literals to get an implied learned clause. Shadow mode leaves the search unchanged and counts conflicts where an earlier clause is already falsified; learn mode uses the clauses for propagation (chronological backtracking, no backjumping).
- Banded tail (55 instances, >1,000 conflicts): 938,635 conflicts from only 3,056 distinct clauses (0.3%). 99.75% of conflicts were preventable (lowest instance 93.5%). Clauses median 4 literals spanning 10 positions (boundary-sized). Keeping them cut conflicts by a median 8.1× per instance (IQR 5.3–15.7×, none worse). Worst instance: 228,533 → 10,605 conflicts, 19.9 s → 0.8 s.
- Uniform controls (5 hardest, n=150): 97% of clauses distinct, 21.5% preventable, clauses ~19 literals spanning ~139 positions; learning gave 1.2×.
- Caveat: the learn mode has no backjumping and misses clauses that become unit right after a backtrack, so it is a lower bound on full CDCL. One instance improved only 1.4×.
- Next: full CDCL (1UIP, backjumping, watched literals) to test whether the tail disappears and treewidth starts predicting effort. Done in Follow-up 3 below.

## Files
- satlab.py — generators, instrumented DPLL, brute-force count/backbone, treewidth (exact + bounds)
- run.py — sweep driver; analyze.py — aggregation and statistics; export.py — dashboard data export
- static_order.py — static-order DPLL on the banded tail (Follow-up 4)
- cbj.py — backjumping-only DPLL, no learning (Follow-up 5)
- banddp.py — width-6 DP for banded instances; reentry.py — shadow/learn re-entry probe
- cdcl_run.py — reruns every instance with MiniSat and CaDiCaL (pip install python-sat); cdcl_analyze.py — DPLL vs CDCL comparison
- results.csv — one row per instance (28,500)
- curve.csv, thresholds.csv, sat_vs_unsat.csv, tw_small.csv, tw_bounds.csv, counts_n20.csv, banded_dp.csv, reentry.csv, summary.json, cdcl_results.csv, cdcl_summary.json — derived tables

Reproduce: `python3 run.py results.csv && python3 analyze.py && python3 banddp.py && python3 reentry.py` (numpy, pandas, scipy, networkx).

## Follow-up 2: looking for "boundary-sized clauses, but learning doesn't help" (anomaly.py, uip.py, uip_wide.py)
Counting argument: if learned clauses stay k literals on region boundaries, there are only ~(#regions)·3^k of them, so a solver that keeps and promptly applies them can't spend exponentially many conflicts. The anomaly can only come from a learner that fails to use what it keeps.
- Banded tail rechecked with learned clauses checked at every node (learn2): median reduction 51× (min 10×) vs 8.1× before. Worst instance 228,533 → 72 conflicts; the earlier 1.4× instance (202,323) → 36. The weak result was an artifact of late propagation. (anomaly_banded.csv)
- Tseitin parity formulas on w × L grids (treewidth ≈ w), always UNSAT:
  - Learning resolved back to decisions: clauses grow with n (13 of 40 vars, span 36), 0% reuse, conflicts exactly 2^(n/3) (512 at n=28, 8,192 at n=40, >60k at n=58). Not boundary-sized, and no help.
  - 1UIP learning (stop at the first unique implication point): clauses exactly w+2 literals (3, 5, 6, 7, 8 for w=2..6), 96–100% reused, conflicts linear in length: +3, +23, +78, +221, +572 per added column for w=2..6. (uip_tseitin.csv, uip_wide.csv)
- Result: no anomaly found. In every case, boundary-sized clauses ⇔ learning helps; cost ≈ length × (growth exponential in boundary width), i.e. n·2^O(treewidth).

## Follow-up 3 (2026-12-19): real CDCL solvers on all 28,500 instances (cdcl_run.py, cdcl_analyze.py)
Every instance regenerated from its seed and solved with MiniSat 2.2 (classic CDCL: 1UIP learning, backjumping, watched literals, restarts) and CaDiCaL 1.9.5 (modern CDCL with inprocessing), via PySAT. All 28,500 answers agree with the original DPLL run; every model checked. Runtime 28 s total. (cdcl_results.csv, cdcl_summary.json)
- The banded tail disappears. Worst DPLL instance (banded, n=150, α=3.5, rep 25): 228,533 conflicts → 27 (MiniSat), 22 (CaDiCaL). The 55 tail instances: 938,635 → 1,108 / 1,192 conflicts in total; max 49 / 44.
- Treewidth now predicts effort. Rank correlation of treewidth upper bound with conflicts, n=100, α 4.0–4.7 (420 instances): DPLL −0.11, MiniSat +0.53, CaDiCaL +0.55. Pooled over n ≥ 40: +0.03 → +0.56 / +0.55. Most of this is between families; within a family it stays weak except uniform (~+0.4, which also tracks α).
- Uniform random stays exponential: peak mean conflicts at n=150 2,726 (DPLL) vs 2,756 (MiniSat) vs 3,528 (CaDiCaL); doubling every 14.9 → 17.1 variables. Learning doesn't rescue unstructured instances.
- Family peaks at n=150 (mean conflicts, MiniSat): uniform 2,756; planted 622; modular 104; banded 21; power-law 21. Banded drops from hardest to easiest; modular gains the most after banded (doubling length 16.4 → 33.2 vars).
- Planted got harder: peak 371 (DPLL) → 622 (MiniSat) / 819 (CaDiCaL). The Jeroslow–Wang heuristic seems to suit planted instances better than CDCL's activity-based branching. Not yet explained.
- UNSAT still costs more: uniform n=150, α 4.2–4.3 medians, UNSAT vs SAT: 2,663 vs 1,007 (MiniSat).
- Conclusion: with clause learning, low treewidth means easy, as the n·2^O(treewidth) bound predicts. The plain-DPLL hardness of banded instances was entirely an artifact of forgetting.

## Follow-up 4 (2026-12-20): static variable order on the banded tail (static_order.py)
Same plain DPLL (unit propagation, chronological backtracking, no learning) but branching on x1, x2, ..., xn in order (positive first) instead of Jeroslow–Wang. Run on the 55 banded tail instances; limit 400,000 decisions. (static_order.csv)
- Correction: the single hardest instance (n=150, α=3.5, rep 25; 228,533 conflicts) is UNSAT. The ~1.1×10^16-solution instance is the second hardest (n=150, α=3.0, rep 21; 202,323 conflicts).
- SAT tail (20 instances): static order fixes every one. 563,626 → 798 conflicts total; median 4,075 → 22. Here the JW heuristic itself caused the blow-up; sweeping the band left to right finds one of the many solutions almost at once.
- UNSAT tail (35): static order is far worse. Median 1,679 → 23,230; 14 of 35 hit the 400k limit. Only 9 improved, including the hardest (228,533 → 903). Without memory, a refutation must re-derive the same window contradictions over and over.
- Modular and power-law at n=150, α=3.5 (30 each): modular all SAT, DPLL median 19 / mean 1,062 / max 21,894 (MiniSat mean 28); power-law all UNSAT, DPLL median 7 / max 14 (MiniSat mean 21). Banded at the same point: median 113, mean 9,309, max 228,533.
- Reading: two different failures. SAT tail = bad branching (fixable by ordering alone). UNSAT tail = no memory (needs learning or backjumping). Backjumping vs learning not yet separated.

## Follow-up 5 (2026-12-20): backjumping without learning (cbj.py)
Same JW-DPLL plus conflict-directed backjumping: every literal carries the set of decision levels it depends on; when a branch fails for reasons that don't involve the current decision, the other value is skipped and the solver jumps straight back. No clauses are learned or kept. Checked against 400 small instances (0 answer mismatches); every tail answer matches. Run on the 55 banded tail instances, the 120 modular instances with >1,000 DPLL conflicts, and the 10 hardest uniform n=150 instances. (cbj_results.csv)
- Banded: backjumping alone closes essentially the whole gap. Hardest instance: DPLL 228,533 → CBJ 21 (MiniSat 27, CaDiCaL 22). Tail totals: SAT 563,626 → 441 (MiniSat 367); UNSAT 375,009 → 943 (MiniSat 741). No timeouts.
- Modular: backjumping helps ~3–7×, learning adds another ~6×. SAT 102,555 → 14,580 → MiniSat 2,303; UNSAT 190,512 → 57,233 → 9,389.
- Uniform (hardest 10): neither helps much. 60,186 → 57,675 (CBJ) → 48,412 (MiniSat).
- Reading: the banded blow-up was chronological backtracking undoing the wrong (irrelevant, far-away) decisions. On banded formulas a conflict depends only on a local window, so jumping to the decision that caused it is enough; remembering it adds little. Learning starts to matter once conflicts cross structure (modular), and nothing tested rescues unstructured random 3-SAT near threshold.

## Verification of the headline instance (verify_headline.py)
`python3 verify_headline.py` regenerates the hardest instance (banded, n=150, α=3.5, rep 25) from its seed and writes it as `headline_instance.cnf` (standard DIMACS, sha256 6757840d…f1dd), so anyone can test it with any solver. Results on a fresh clone:
- Plain DPLL: UNSAT, 228,533 conflicts. DPLL + backjumping: UNSAT, 21 conflicts.
- MiniSat 27, Glucose 31, Lingeling 8, CaDiCaL 22 conflicts; all four say UNSAT.
- Glucose's DRUP proof (31 steps) is checked step by step by a separate reverse-unit-propagation checker in the script, ending in the empty clause: the instance provably has no solution.
Conflict counts are measurements of these specific implementations; other solvers or heuristics give different counts.
- Independent check with drat-trim (Marijn Heule's standard DRAT checker, commit 2e3b2dc): `drat-trim headline_instance.cnf headline_proof.drat` → `s VERIFIED`. The unsatisfiable core uses 54 of the 525 clauses. drat-trim rejects a fake proof on this instance and this proof on a satisfiable instance (`s NOT VERIFIED`).
- Narrowing it down (`narrow.py`, `smallest_core.cnf`): the smallest unsatisfiable subset is 45 rules on 34 consecutive-ish switches (x20–x55); removing any one rule makes it satisfiable. Read left to right, the rules on x20–x39 allow exactly one ending (x36 on, x37 off, x39 on); that forced state passes down the band window by window (each window allows exactly one setting) until x50 off, x51 off, x54 on. The last two rules then demand x55 off and x55 on.
