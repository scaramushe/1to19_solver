"""Sum of 10 / Number Match / Take Ten — Game Engine

Board: flat sequence of single digits (0-9), with None for removed cells,
displayed in rows of `width` columns (default 9).

Match rules:
  - Two digits can be matched if they are EQUAL or SUM TO 10
  - AND they are ADJACENT:
    * Linear: next active cell in row-major order (left→right, top→bottom)
    * Vertical: nearest active cell in the same column
"""
from __future__ import annotations

import random
from collections import defaultdict


class Board:
    __slots__ = ('cells', 'width', '_active', '_key')

    def __init__(self, cells, width=9):
        self.cells = tuple(cells)
        self.width = width
        self._active = None
        self._key = None

    # ── factories ──────────────────────────────────────────────

    @staticmethod
    def standard(width=9) -> Board:
        """Standard 1-19 board with 10 omitted (digits 1..9,11..19)."""
        d = []
        for n in list(range(1, 10)) + list(range(11, 20)):
            d.extend(int(c) for c in str(n))
        return Board(d, width)

    @staticmethod
    def seeded(seed: int, count: int = 27, width: int = 9) -> Board:
        """Reproducible random board (digits 1-9, no zeros)."""
        rng = random.Random(seed)
        return Board([rng.randint(1, 9) for _ in range(count)], width)

    @staticmethod
    def from_digits(digits, width=9) -> Board:
        return Board([int(d) for d in digits], width)

    # ── state / identity ──────────────────────────────────────

    @property
    def active(self) -> list[int]:
        if self._active is None:
            self._active = [i for i, c in enumerate(self.cells) if c is not None]
        return self._active

    @property
    def key(self):
        if self._key is None:
            self._key = frozenset((i, self.cells[i]) for i in self.active)
        return self._key

    def __hash__(self):
        return hash(self.key)

    def __eq__(self, other):
        return isinstance(other, Board) and self.key == other.key

    @property
    def n_active(self) -> int:
        return len(self.active)

    def solved(self) -> bool:
        return self.n_active == 0

    def coord(self, idx: int) -> tuple[int, int]:
        return divmod(idx, self.width)

    def coord_label(self, idx: int) -> str:
        row, col = self.coord(idx)
        return f'r{row + 1}c{col + 1}'

    # ── move generation ───────────────────────────────────────

    @staticmethod
    def _can_match(a: int, b: int) -> bool:
        return a == b or a + b == 10

    def moves(self) -> list[tuple[int, int]]:
        """All valid (i, j) pairs with i < j."""
        act = self.active
        if len(act) < 2:
            return []

        seen = set()
        result = []

        def _try(i, j):
            pair = (i, j) if i < j else (j, i)
            if pair not in seen and self._can_match(self.cells[i], self.cells[j]):
                seen.add(pair)
                result.append(pair)

        # linear neighbours
        for k in range(len(act) - 1):
            _try(act[k], act[k + 1])

        # vertical neighbours (same column, nearest active below)
        cols = defaultdict(list)
        for idx in act:
            cols[idx % self.width].append(idx)
        for col_idxs in cols.values():
            for k in range(len(col_idxs) - 1):
                _try(col_idxs[k], col_idxs[k + 1])

        return result

    # ── actions (immutable — return new Board) ────────────────

    def apply(self, i: int, j: int) -> Board:
        c = list(self.cells)
        c[i] = None
        c[j] = None
        return Board(c, self.width)

    def append_remaining(self) -> Board:
        rem = [self.cells[i] for i in self.active]
        if not rem:
            return self
        return Board(list(self.cells) + rem, self.width)

    # ── analysis ──────────────────────────────────────────────

    def digit_freq(self) -> dict[int, int]:
        freq: dict[int, int] = defaultdict(int)
        for i in self.active:
            freq[self.cells[i]] += 1
        return dict(sorted(freq.items()))

    def match_potential(self) -> dict[int, int]:
        """For each active digit, how many OTHER active digits could pair with it."""
        freq = self.digit_freq()
        pot: dict[int, int] = {}
        for d, cnt in freq.items():
            partners = 0
            # same-number matches
            partners += cnt - 1
            # complement matches
            comp = 10 - d
            if comp != d and 0 <= comp <= 9:
                partners += freq.get(comp, 0)
            pot[d] = partners
        return pot

    def dead_digits(self) -> list[int]:
        """Indices whose digit has zero match partners on the entire board."""
        pot = self.match_potential()
        return [i for i in self.active if pot.get(self.cells[i], 0) == 0]

    # ── display ───────────────────────────────────────────────

    def show(self, highlight: set | None = None) -> str:
        w = self.width
        hl = highlight or set()
        lines = []
        cell_width = 5
        nrows = (len(self.cells) + w - 1) // w
        header = '     ' + ''.join(f'{f"c{c + 1}":^{cell_width}}' for c in range(w))
        lines.append(header)
        for r in range(nrows):
            parts = []
            for c in range(w):
                idx = r * w + c
                if idx >= len(self.cells):
                    break
                v = self.cells[idx]
                if idx in hl:
                    parts.append(f'_{v}_')
                elif v is None:
                    parts.append('.')
                else:
                    parts.append(str(v))
            lines.append(f'r{r + 1:>2}| ' + ''.join(f'{part:^{cell_width}}' for part in parts))
        return '\n'.join(lines)

    def show_compact(self) -> str:
        return ''.join(str(self.cells[i]) for i in self.active)

    def __repr__(self):
        return f'Board({self.n_active} active, {len(self.cells)} cells)'
