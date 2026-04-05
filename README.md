# 1to19 Solver

Python solver for the **Sum of 10 / Number Match / Take Ten / 1-19** puzzle.

It supports:

1. the standard **1-19** starting board
2. reproducible **seeded random boards**
3. custom digit strings
4. multiple solving strategies with side-by-side comparison
5. step-by-step replay with board coordinates and highlighted next move

## Standard board

The built-in standard board is:

```text
123456789
111213141
516171819
```

This intentionally **omits 10**, so there are no zeroes in the standard puzzle.

## Rules modeled by the solver

Two digits can be removed if:

1. they are equal, **or**
2. they sum to 10

and they are adjacent either:

1. in reading order (next active cell left-to-right, top-to-bottom), or
2. vertically in the same column (next active cell below, skipping cleared cells)

When no moves remain, the active digits are appended to the end of the board.

## Files

| File | Purpose |
|---|---|
| `game.py` | Immutable board model, move generation, board rendering, pattern analysis |
| `solvers.py` | Greedy, DFS, Beam, MCTS, and Hybrid solvers |
| `main.py` | CLI, analysis output, comparison table, verbose replay |

## Solvers

| Solver | Notes |
|---|---|
| `greedy` | Fast heuristic with randomized restarts |
| `dfs` | Depth-first search with transposition table and time limit |
| `beam` | Best overall default; strongest balance of quality and runtime |
| `mcts` | Flat Monte-Carlo playouts |
| `hybrid` | Beam-based variant that also explores a forced-move path |

## Usage

Run with a normal Python 3 installation:

```bash
python main.py
```

On the current dev machine, `wsl python3` is used because native Windows Python is not installed and `python.exe` resolves to the Microsoft Store stub.

### Examples

Standard board, all solvers:

```bash
python main.py --new
```

Seeded random board:

```bash
python main.py --seed 42
```

Verbose replay for visual verification:

```bash
python main.py --seed 42 --solver beam -v
```

Custom digits:

```bash
python main.py --digits 123456789 --solver beam
```

Board analysis:

```bash
python main.py --new --analyze
```

## Replay output

Verbose mode shows:

1. coordinates as `rXcY`
2. the board state produced by the previous move
3. the **next** pair highlighted in-board as `_A_`

Example:

```text
Step   6: Match r2c5 ↔ r2c6 → 4=4
      c1   c2   c3   c4   c5   c6   c7   c8   c9
r 1|   2    1    5    .    .    .    .    .    .
r 2|   .    1    1    2   _4_  _4_   9    .    9
r 3|   4    9    7    4    8    5    1    .    .
```

## Benchmark summary

Across the standard board plus several seeded boards:

| Solver | Solve rate | Main takeaway |
|---|---:|---|
| Beam | 6/6 | Best overall default |
| Hybrid | 6/6 | Sometimes slightly better path, but much slower |
| Greedy | 4/6 | Fastest simple heuristic |
| DFS | 4/6 | Strong on easy boards, limited by timeout |
| MCTS | 3/6 | Fast stochastic option, weaker quality |

## Dependencies

No third-party packages are required. The project uses only the Python standard library.

## License

This project is licensed under **CC BY-NC-SA 4.0**. See [`LICENSE`](LICENSE).
