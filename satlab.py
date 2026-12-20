"""3-SAT experiment lab: generators, instrumented DPLL, brute-force #SAT, treewidth.

Literals are nonzero ints: +(v+1) means x_v, -(v+1) means NOT x_v. Variables 0..n-1.
"""
import math, random, time
import numpy as np
import networkx as nx
from networkx.algorithms.approximation import treewidth_min_fill_in, treewidth_min_degree

# ---------------------------------------------------------------- generators
def _signs(rng, vs):
    return tuple((v + 1) * (1 if rng.random() < 0.5 else -1) for v in vs)

def gen_uniform(n, m, rng, **kw):
    return [_signs(rng, rng.sample(range(n), 3)) for _ in range(m)]

def gen_planted(n, m, rng, **kw):
    """Uniform clauses conditioned on a hidden assignment satisfying them (always SAT)."""
    sigma = [rng.random() < 0.5 for _ in range(n)]
    out = []
    while len(out) < m:
        c = _signs(rng, rng.sample(range(n), 3))
        if any((l > 0) == sigma[abs(l) - 1] for l in c):
            out.append(c)
    return out

def gen_modular(n, m, rng, k=4, p_in=0.9, **kw):
    """k equal communities; a clause stays inside one community with prob p_in."""
    k = max(1, min(k, n // 5))  # keep communities >= 5 variables
    comms = [list(range(i * n // k, (i + 1) * n // k)) for i in range(k)]
    out = []
    for _ in range(m):
        if rng.random() < p_in:
            vs = rng.sample(rng.choice(comms), 3)
        else:
            vs = rng.sample(range(n), 3)
        out.append(_signs(rng, vs))
    return out

def gen_banded(n, m, rng, w=6, **kw):
    """Variables on a line; each clause spans a window of width w (bounded bandwidth -> treewidth <= w)."""
    out = []
    for _ in range(m):
        a = rng.randrange(0, n - w)
        vs = [a] + rng.sample(range(a + 1, a + w + 1), 2)
        out.append(_signs(rng, vs))
    return out

def gen_powerlaw(n, m, rng, beta=2.5, **kw):
    """Scale-free variable frequencies (Ansotegui et al. model): P(i) ~ i^(-1/(beta-1))."""
    wts = [(i + 1) ** (-1.0 / (beta - 1)) for i in range(n)]
    perm = list(range(n)); rng.shuffle(perm)
    out = []
    for _ in range(m):
        vs = set()
        while len(vs) < 3:
            vs.add(perm[rng.choices(range(n), weights=wts)[0]])
        out.append(_signs(rng, list(vs)))
    return out

GENERATORS = {
    "uniform": gen_uniform,
    "planted": gen_planted,
    "modular": gen_modular,
    "banded": gen_banded,
    "powerlaw": gen_powerlaw,
}

# ---------------------------------------------------------------- DPLL
class DPLL:
    """DPLL with unit propagation and two-sided Jeroslow-Wang branching.
    Counts decisions (branch nodes), conflicts (dead leaves), propagations (assignments)."""

    def __init__(self, n, clauses, node_limit=10**7):
        self.n, self.cl = n, clauses
        self.m = len(clauses)
        self.occ = [[] for _ in range(2 * n)]
        for ci, c in enumerate(clauses):
            for l in c:
                self.occ[self._li(l)].append(ci)
        self.val = [0] * n
        self.nsat = [0] * self.m
        self.nfalse = [0] * self.m
        self.trail = []
        self.decisions = self.conflicts = self.props = 0
        self.node_limit = node_limit
        self.model = None

    @staticmethod
    def _li(l):
        return 2 * (abs(l) - 1) + (1 if l < 0 else 0)

    def _set(self, lit):
        """Assign lit true, update counters, push to trail. Returns list of new units or None on conflict."""
        v = abs(lit) - 1
        self.val[v] = 1 if lit > 0 else -1
        self.trail.append(lit)
        self.props += 1
        for ci in self.occ[self._li(lit)]:
            self.nsat[ci] += 1
        units, conflict = [], False
        for ci in self.occ[self._li(-lit)]:
            self.nfalse[ci] += 1
            if self.nsat[ci] == 0 and not conflict:
                k = len(self.cl[ci]) - self.nfalse[ci]
                if k == 0:
                    conflict = True
                elif k == 1:
                    for l in self.cl[ci]:
                        if self.val[abs(l) - 1] == 0:
                            units.append(l); break
        return None if conflict else units

    def _undo_to(self, mark):
        while len(self.trail) > mark:
            lit = self.trail.pop()
            self.val[abs(lit) - 1] = 0
            for ci in self.occ[self._li(lit)]:
                self.nsat[ci] -= 1
            for ci in self.occ[self._li(-lit)]:
                self.nfalse[ci] -= 1

    def _propagate(self, lit):
        q = [lit]
        while q:
            l = q.pop()
            vv = self.val[abs(l) - 1]
            if vv != 0:
                if (vv > 0) != (l > 0):
                    return False
                continue
            units = self._set(l)
            if units is None:
                return False
            q.extend(units)
        return True

    def _choose(self):
        score = {}
        any_open = False
        for ci in range(self.m):
            if self.nsat[ci]:
                continue
            any_open = True
            free = len(self.cl[ci]) - self.nfalse[ci]
            w = 2.0 ** (-free)
            for l in self.cl[ci]:
                if self.val[abs(l) - 1] == 0:
                    score[l] = score.get(l, 0.0) + w
        if not any_open:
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
            self.model = list(self.val)
            return True
        self.decisions += 1
        for l in (lit, -lit):
            mark = len(self.trail)
            if self._propagate(l) and self._search():
                return True
            self.conflicts += 0  # conflicts counted at leaves below
            self._undo_to(mark)
        return False

    def solve(self):
        t = time.perf_counter()
        # top-level unit clauses (none in 3-SAT, kept for generality)
        sat = self._search_root()
        self.time = time.perf_counter() - t
        return sat

    def _search_root(self):
        return self._search_counted()

    def _search_counted(self):
        if self.decisions > self.node_limit:
            raise TimeoutError
        lit = self._choose()
        if lit == 0:
            self.model = list(self.val)
            return True
        self.decisions += 1
        for l in (lit, -lit):
            mark = len(self.trail)
            ok = self._propagate(l)
            if not ok:
                self.conflicts += 1
            elif self._search_counted():
                return True
            self._undo_to(mark)
        return False


def check_model(clauses, model):
    return all(any((l > 0) == (model[abs(l) - 1] > 0) for l in c) for c in clauses)

# ---------------------------------------------------------------- brute-force #SAT
def count_and_backbone(n, clauses):
    """Returns (#models, backbone size = #vars fixed to the same value in every model)."""
    idx = np.arange(1 << n, dtype=np.uint32)
    bits = [((idx >> v) & 1).astype(bool) for v in range(n)]
    ok = np.ones(1 << n, dtype=bool)
    for c in clauses:
        cs = np.zeros(1 << n, dtype=bool)
        for l in c:
            b = bits[abs(l) - 1]
            cs |= b if l > 0 else ~b
        ok &= cs
    cnt = int(ok.sum())
    if cnt == 0:
        return 0, None
    bb = 0
    for v in range(n):
        s = int(bits[v][ok].sum())
        bb += (s == 0 or s == cnt)
    return cnt, bb

def count_models(n, clauses):
    assert n <= 22
    idx = np.arange(1 << n, dtype=np.uint32)
    bits = [((idx >> v) & 1).astype(bool) for v in range(n)]
    ok = np.ones(1 << n, dtype=bool)
    for c in clauses:
        cs = np.zeros(1 << n, dtype=bool)
        for l in c:
            b = bits[abs(l) - 1]
            cs |= b if l > 0 else ~b
        ok &= cs
        if not ok.any():
            return 0
    return int(ok.sum())

# ---------------------------------------------------------------- treewidth
def primal_graph(n, clauses):
    G = nx.Graph(); G.add_nodes_from(range(n))
    for c in clauses:
        vs = [abs(l) - 1 for l in c]
        G.add_edges_from([(vs[0], vs[1]), (vs[0], vs[2]), (vs[1], vs[2])])
    return G

def tw_upper(G):
    return min(treewidth_min_fill_in(G)[0], treewidth_min_degree(G)[0])

def tw_lower_mmd_plus(G):
    """Minor-min-width / MMD+ (min-d): contract min-degree vertex into its min-degree neighbour."""
    H = {v: set(G[v]) for v in G}
    lb = 0
    while len(H) > 1:
        v = min(H, key=lambda x: len(H[x]))
        lb = max(lb, len(H[v]))
        if not H[v]:
            del H[v]; continue
        u = min(H[v], key=lambda x: len(H[x]))
        for w in H[v]:
            if w != u:
                H[w].discard(v); H[w].add(u); H[u].add(w)
        H[u].discard(v); H[u].discard(u)
        del H[v]
    return lb

def tw_exact(G):
    """Exact treewidth via the O*(2^n) elimination-set DP (Bodlaender et al. 2006). n <= ~16."""
    nodes = list(G.nodes()); n = len(nodes); pos = {v: i for i, v in enumerate(nodes)}
    adj = [0] * n
    for a, b in G.edges():
        adj[pos[a]] |= 1 << pos[b]; adj[pos[b]] |= 1 << pos[a]
    def Q(S, v):
        comp = fr = 1 << v
        while fr:
            nb = 0; f = fr
            while f:
                b = f & -f; nb |= adj[b.bit_length() - 1]; f ^= b
            fr = nb & S & ~comp; comp |= fr
        out = 0; c = comp
        while c:
            b = c & -c; out |= adj[b.bit_length() - 1]; c ^= b
        return bin(out & ~(S | (1 << v))).count("1")
    full = (1 << n) - 1
    TW = [0] * (1 << n); TW[0] = -1
    for S in range(1, 1 << n):
        best = n; s = S
        while s:
            b = s & -s; v = b.bit_length() - 1; s ^= b
            r = S ^ b
            t = TW[r]
            if t >= best: continue
            q = Q(r, v)
            t = max(t, q)
            if t < best: best = t
        TW[S] = best
    return TW[full]
