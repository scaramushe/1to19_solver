"""Sum-of-10 Solver Strategies.

1. GreedySolver  - randomized restarts with heuristic
2. DFSSolver     - DFS + transposition table
3. BeamSolver    - beam search
4. MCTSSolver    - Monte-Carlo playouts
5. HybridSolver  - forced moves + dual-path beam
"""
from __future__ import annotations

import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from game import Board


@dataclass
class SolveResult:
    moves: list
    final_board: Board
    stats: dict = field(default_factory=dict)
    solver_name: str = ''

    @property
    def solved(self):
        return self.final_board.solved()

    @property
    def n_moves(self):
        return sum(1 for m in self.moves if m != 'APPEND')

    @property
    def n_appends(self):
        return sum(1 for m in self.moves if m == 'APPEND')

    @property
    def cells_cleared(self):
        return self.n_moves * 2


_CG = ((1, 9), (2, 8), (3, 7), (4, 6), (5, 5))


def analyze_board(board):
    freq = board.digit_freq()
    groups = {(a, b): (freq.get(a, 0), freq.get(b, 0)) for a, b in _CG}
    groups[(0, 0)] = (freq.get(0, 0), 0)
    forced = []
    mvs = board.moves()
    pc = defaultdict(list)
    for i, j in mvs:
        pc[i].append((i, j))
        pc[j].append((i, j))
    for idx, pairs in pc.items():
        if len(pairs) == 1:
            forced.append(pairs[0])
    return {
        'freq': freq, 'groups': groups,
        'match_potential': board.match_potential(),
        'dead_digits': board.dead_digits(),
        'forced_moves': list(set(forced)),
        'total_active': board.n_active,
    }


def _sf(board, i, j, freq):
    """Fast O(1) move score."""
    a, b = board.cells[i], board.cells[j]
    sc = 5.0 / max(freq.get(a, 1), 1) + 5.0 / max(freq.get(b, 1), 1)
    if a + b == 10 and a != b:
        sc += 1.0
    n, w = len(board.cells), board.width
    if i < w or i >= n - w:
        sc += 0.5
    if j < w or j >= n - w:
        sc += 0.5
    return sc


def _sla(board, i, j, freq):
    """1-ply lookahead score. O(N)."""
    return _sf(board, i, j, freq) + len(board.apply(i, j).moves()) * 1.5


# ═══════════════════════════════════════════════
#  1. GREEDY — randomized restarts
# ═══════════════════════════════════════════════

class GreedySolver:
    def __init__(self, max_appends=5, restarts=200):
        self.max_appends = max_appends
        self.restarts = restarts

    def solve(self, board):
        t0 = time.time()
        best = None
        tn = 0
        for r in range(self.restarts):
            res = self._run(board, r > 0, r)
            tn += res.stats.get('nodes', 0)
            if best is None or res.final_board.n_active < best.final_board.n_active:
                best = res
            if best.solved:
                break
        best.stats.update({'nodes': tn, 'time_s': time.time() - t0, 'restarts': r + 1})
        return best

    def _run(self, board, randomize, seed):
        rng = random.Random(seed) if randomize else None
        path, cur, app, nd = [], board, 0, 0
        while not cur.solved():
            mvs = cur.moves()
            nd += 1
            if mvs:
                freq = cur.digit_freq()
                fn = _sla if cur.n_active < 80 else _sf
                scored = sorted(mvs, key=lambda m: fn(cur, m[0], m[1], freq), reverse=True)
                if randomize and len(scored) > 1:
                    best = scored[rng.randint(0, min(2, len(scored) - 1))]
                else:
                    best = scored[0]
                cur = cur.apply(*best)
                path.append(best)
            else:
                if app >= self.max_appends:
                    break
                cur = cur.append_remaining()
                path.append('APPEND')
                app += 1
        return SolveResult(path, cur,
                           {'nodes': nd, 'initial': board.n_active}, 'Greedy')


# ═══════════════════════════════════════════════
#  2. DFS
# ═══════════════════════════════════════════════

class DFSSolver:
    def __init__(self, time_limit=30.0, max_appends=3):
        self.time_limit = time_limit
        self.max_appends = max_appends

    def solve(self, board):
        t0 = time.time()
        dl = t0 + self.time_limit
        self._n = 0
        self._best = None
        self._br = board.n_active
        self._stop = False
        vis = set()
        self._dfs(board, [], vis, dl, 0)
        final = board
        if self._best:
            for a in self._best:
                final = final.append_remaining() if a == 'APPEND' else final.apply(*a)
        el = time.time() - t0
        return SolveResult(
            self._best or [], final,
            {'nodes': self._n, 'visited': len(vis), 'time_s': el,
             'initial': board.n_active,
             'timed_out': el >= self.time_limit * 0.95},
            'DFS')

    def _dfs(self, board, path, vis, dl, au):
        if self._stop:
            return False
        self._n += 1
        if self._n % 200 == 0 and time.time() > dl:
            self._stop = True
            return False
        if board.solved():
            self._best = path[:]
            self._br = 0
            return True
        if board.n_active < self._br:
            self._br = board.n_active
            self._best = path[:]
        k = board.key
        if k in vis:
            return False
        vis.add(k)
        mvs = board.moves()
        if mvs:
            freq = board.digit_freq()
            mvs.sort(key=lambda m: _sf(board, m[0], m[1], freq), reverse=True)
            for m in mvs:
                path.append(m)
                if self._dfs(board.apply(*m), path, vis, dl, au):
                    return True
                path.pop()
        elif au < self.max_appends:
            nb = board.append_remaining()
            if nb.key not in vis:
                path.append('APPEND')
                if self._dfs(nb, path, vis, dl, au + 1):
                    return True
                path.pop()
        return False


# ═══════════════════════════════════════════════
#  3. BEAM
# ═══════════════════════════════════════════════

class BeamSolver:
    def __init__(self, beam_width=1000, max_appends=5):
        self.bw = beam_width
        self.ma = max_appends

    def solve(self, board):
        t0 = time.time()
        ini = board.n_active
        nd = 0
        beam = [(board, [], 0)]
        vis = {board.key}
        br, bp = None, ini

        while beam:
            cands = []
            for cur, cp, ca in beam:
                if cur.solved():
                    return SolveResult(
                        cp, cur,
                        {'nodes': nd, 'time_s': time.time() - t0, 'initial': ini},
                        f'Beam({self.bw})')
                mvs = cur.moves()
                nd += 1
                if mvs:
                    for m in mvs:
                        nb = cur.apply(*m)
                        k = nb.key
                        if k in vis:
                            continue
                        vis.add(k)
                        np_ = cp + [m]
                        nd += 1
                        sc = nb.n_active - len(nb.moves()) * 0.01
                        cands.append((sc, nd, nb, np_, ca))
                        if nb.n_active < bp:
                            bp = nb.n_active
                            br = (nb, np_)
                elif ca < self.ma:
                    nb = cur.append_remaining()
                    k = nb.key
                    if k not in vis:
                        vis.add(k)
                        np_ = cp + ['APPEND']
                        nd += 1
                        sc = nb.n_active - len(nb.moves()) * 0.01
                        cands.append((sc, nd, nb, np_, ca + 1))
            cands.sort(key=lambda x: x[0])
            beam = [(b, p, a) for _, _, b, p, a in cands[:self.bw]]

        fb, fp = br if br else (board, [])
        return SolveResult(
            fp, fb,
            {'nodes': nd, 'time_s': time.time() - t0, 'initial': ini},
            f'Beam({self.bw})')


# ═══════════════════════════════════════════════
#  4. MCTS
# ═══════════════════════════════════════════════

class MCTSSolver:
    def __init__(self, simulations=200, max_appends=5):
        self.sims = simulations
        self.ma = max_appends

    def solve(self, board):
        t0 = time.time()
        ini = board.n_active
        path, cur, app, tp = [], board, 0, 0
        rng = random.Random(42)

        while not cur.solved():
            mvs = cur.moves()
            if not mvs:
                if app >= self.ma:
                    break
                cur = cur.append_remaining()
                path.append('APPEND')
                app += 1
                continue
            if len(mvs) == 1:
                cur = cur.apply(*mvs[0])
                path.append(mvs[0])
                continue
            sp = max(5, self.sims // len(mvs))
            bm, bs = mvs[0], -1.0
            for m in mvs:
                ch = cur.apply(*m)
                tot = sum(self._po(ch, rng) for _ in range(sp))
                tp += sp
                avg = tot / sp
                if avg > bs:
                    bs, bm = avg, m
            cur = cur.apply(*bm)
            path.append(bm)

        return SolveResult(
            path, cur,
            {'nodes': tp, 'time_s': time.time() - t0, 'initial': ini},
            f'MCTS({self.sims})')

    def _po(self, board, rng):
        ini = board.n_active
        if ini == 0:
            return 1.0
        cur, ap = board, 0
        while not cur.solved():
            mvs = cur.moves()
            if not mvs:
                if ap >= 3:
                    break
                cur = cur.append_remaining()
                ap += 1
                continue
            cur = cur.apply(*rng.choice(mvs))
        return (ini - cur.n_active) / ini


# ═══════════════════════════════════════════════
#  5. HYBRID — forced moves + dual-path beam
# ═══════════════════════════════════════════════

class HybridSolver:
    """Tries beam search from two starting points:
    (a) after executing forced moves, (b) from scratch.
    Returns best result.
    """
    def __init__(self, beam_width=1000, max_appends=5):
        self.bw = beam_width
        self.ma = max_appends

    def solve(self, board):
        t0 = time.time()
        ini = board.n_active
        nd = 0
        results = []

        for use_forced in [True, False]:
            cur, path = board, []
            if use_forced:
                changed = True
                while changed:
                    changed = False
                    mvs = cur.moves()
                    pc = defaultdict(list)
                    for i, j in mvs:
                        pc[i].append((i, j))
                        pc[j].append((i, j))
                    for idx, pairs in pc.items():
                        if len(pairs) == 1:
                            i, j = pairs[0]
                            cur = cur.apply(i, j)
                            path.append((i, j))
                            nd += 1
                            changed = True
                            break

            # beam search from this starting point
            beam = [(cur, path[:], 0)]
            vis = {cur.key}
            br, bp = None, cur.n_active

            while beam:
                cands = []
                for b, p, ap in beam:
                    if b.solved():
                        return SolveResult(
                            p, b,
                            {'nodes': nd, 'time_s': time.time() - t0,
                             'initial': ini},
                            'Hybrid')
                    mvs = b.moves()
                    nd += 1
                    if mvs:
                        for m in mvs:
                            nb = b.apply(*m)
                            k = nb.key
                            if k in vis:
                                continue
                            vis.add(k)
                            np_ = p + [m]
                            nd += 1
                            sc = nb.n_active - len(nb.moves()) * 0.01
                            cands.append((sc, nd, nb, np_, ap))
                            if nb.n_active < bp:
                                bp = nb.n_active
                                br = (nb, np_)
                    elif ap < self.ma:
                        nb = b.append_remaining()
                        k = nb.key
                        if k not in vis:
                            vis.add(k)
                            np_ = p + ['APPEND']
                            nd += 1
                            sc = nb.n_active - len(nb.moves()) * 0.01
                            cands.append((sc, nd, nb, np_, ap + 1))
                cands.sort(key=lambda x: x[0])
                beam = [(b2, p2, a2) for _, _, b2, p2, a2 in cands[:self.bw]]

            if br:
                results.append(SolveResult(
                    br[1], br[0],
                    {'nodes': nd, 'time_s': time.time() - t0, 'initial': ini},
                    'Hybrid'))
            if br and br[0].solved():
                break

        if not results:
            return SolveResult(
                [], board,
                {'nodes': nd, 'time_s': time.time() - t0, 'initial': ini},
                'Hybrid')
        return min(results, key=lambda r: (not r.solved, r.final_board.n_active, r.n_appends))
