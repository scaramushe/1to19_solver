"""Sum of 10 / Number Match / Take Ten — CLI puzzle solver.

Usage:
  python main.py                     # standard 1-19 game, all solvers
  python main.py --seed 42           # seeded random board
  python main.py --solver greedy -v  # single solver, verbose replay
"""
from __future__ import annotations

import argparse
import sys

from game import Board
from solvers import (
    GreedySolver, DFSSolver, BeamSolver, MCTSSolver, HybridSolver,
    SolveResult, analyze_board,
)

SOLVER_MAP = {
    'greedy': lambda args: GreedySolver(),
    'dfs':    lambda args: DFSSolver(time_limit=args.time_limit),
    'beam':   lambda args: BeamSolver(beam_width=args.beam_width),
    'mcts':   lambda args: MCTSSolver(simulations=args.simulations),
    'hybrid': lambda args: HybridSolver(beam_width=args.beam_width),
}

SOLVER_ORDER = ['greedy', 'dfs', 'beam', 'mcts', 'hybrid']


# ── Board construction ──────────────────────────────────────────────

def build_board(args) -> Board:
    """Create Board from CLI arguments."""
    if args.digits:
        for ch in args.digits:
            if ch not in '0123456789':
                print(f"Error: invalid character '{ch}' in --digits (expected 0-9)")
                sys.exit(1)
        return Board.from_digits(args.digits, args.width)
    if args.seed is not None:
        return Board.seeded(args.seed, args.count, args.width)
    return Board.standard(args.width)


def print_digit_freq(board: Board):
    """Print digit frequency summary line."""
    freq = board.digit_freq()
    parts = [f'{d}×{n}' for d, n in sorted(freq.items()) if n > 0]
    print(f'  Digits ({board.n_active}): {", ".join(parts)}')


def fmt_pos(board: Board, idx: int) -> str:
    return board.coord_label(idx)


def fmt_pair(board: Board, i: int, j: int) -> str:
    return f'{fmt_pos(board, i)} ↔ {fmt_pos(board, j)}'


# ── Analysis ────────────────────────────────────────────────────────

def print_analysis(board: Board):
    """Print analyze_board() output as a formatted table."""
    info = analyze_board(board)

    print('\n── Board Analysis ─────────────────────────────')
    print(f'  Active cells : {info["total_active"]}')

    freq = info['freq']
    parts = [f'{d}×{n}' for d, n in sorted(freq.items()) if n > 0]
    print(f'  Frequency    : {", ".join(parts)}')

    print('  Pair groups:')
    for (a, b), (ca, cb) in sorted(info['groups'].items()):
        if a == b:
            print(f'    {a}={a:<6} count={ca}')
        else:
            print(f'    {a}+{b}=10  count {a}={ca}, {b}={cb}')

    mp = info['match_potential']
    low = [(d, n) for d, n in sorted(mp.items()) if 0 < n <= 2]
    if low:
        print(f'  Low-potential : {", ".join(f"{d}({n})" for d, n in low)}')

    dead = info['dead_digits']
    if dead:
        vals = [board.cells[i] for i in dead]
        coords = ', '.join(fmt_pos(board, i) for i in dead)
        print(f'  Dead cells   : {vals} at {coords}')
    else:
        print('  Dead cells   : none')

    forced = info['forced_moves']
    if forced:
        print(f'  Forced moves : {len(forced)}')
        for i, j in forced[:5]:
            print(f'    {fmt_pair(board, i, j)} → {board.cells[i]}+{board.cells[j]}')
    print()


# ── Result display ──────────────────────────────────────────────────

def format_status(result: SolveResult, initial_active: int) -> str:
    if result.solved:
        return 'SOLVED ✓'
    rem = result.final_board.n_active
    return f'PARTIAL: {rem} remaining (started with {initial_active})'


def print_result(result: SolveResult, initial_active: int, quiet: bool = False):
    """Print a single solver result."""
    status = format_status(result, initial_active)
    time_s = result.stats.get('time_s', 0)
    nodes = result.stats.get('nodes', 0)

    if quiet:
        tag = '✓' if result.solved else '✗'
        print(f'  {result.solver_name:<14} {tag}  moves={result.n_moves}  '
              f'appends={result.n_appends}  {time_s:.2f}s')
        return

    print(f'\n=== {result.solver_name} ===')
    print(f'Result: {status}')
    print(f'Moves: {result.n_moves} matches + {result.n_appends} appends')
    print(f'Time: {time_s:.2f}s | Nodes: {nodes:,}')
    if result.stats.get('timed_out'):
        print('  ⚠ Timed out (best partial result shown)')


# ── Replay ──────────────────────────────────────────────────────────

def replay_solution(board: Board, result: SolveResult):
    """Step-by-step replay with one board per step."""
    current = board
    for step_num, action in enumerate(result.moves, 1):
        if action == 'APPEND':
            print(f'\nStep {step_num:>3}: APPEND remaining ({current.n_active} digits)')
            print(current.show(), end='\n\n')
            current = current.append_remaining()
        else:
            i, j = action
            a, b = current.cells[i], current.cells[j]
            op = f'{a}+{b}=10' if a + b == 10 else f'{a}={b}'
            print(f'\nStep {step_num:>3}: Match {fmt_pair(current, i, j)} → {op}')
            print(current.show(highlight={i, j}), end='\n\n')
            current = current.apply(i, j)

    remaining = current.n_active
    print('Final board:')
    print(current.show(), end='\n\n')
    if remaining == 0:
        print('\n  ✓ Board cleared!')
    else:
        print(f'\n  ✗ {remaining} cells remaining')


# ── Comparison table ────────────────────────────────────────────────

def _solver_label(result: SolveResult) -> str:
    """Short display name for solver, with parameter if applicable."""
    name = result.solver_name.replace('Solver', '')
    if 'Beam' in result.solver_name:
        w = result.stats.get('beam_width', '')
        return f'Beam({w})' if w else name
    if 'MCTS' in result.solver_name:
        s = result.stats.get('simulations', '')
        return f'MCTS({s})' if s else name
    return name


def comparison_table(results: list[SolveResult]):
    """Print Unicode box-drawing comparison table."""
    print('\n╔════════════════╦══════════╦═══════╦═════════╦══════════╦══════════╗')
    print('║ Solver         ║ Status   ║ Moves ║ Appends ║ Time     ║ Nodes    ║')
    print('╠════════════════╬══════════╬═══════╬═════════╬══════════╬══════════╣')
    for r in results:
        label = _solver_label(r).ljust(14)
        st = ('SOLVED' if r.solved else 'FAIL').ljust(8)
        mv = str(r.n_moves).rjust(5)
        ap = str(r.n_appends).rjust(7)
        t = f'{r.stats.get("time_s", 0):.2f}s'.rjust(8)
        nd = f'{r.stats.get("nodes", 0):,}'.rjust(8)
        print(f'║ {label} ║ {st} ║ {mv} ║ {ap} ║ {t} ║ {nd} ║')
    print('╚════════════════╩══════════╩═══════╩═════════╩══════════╩══════════╝')


# ── Best-result selection ───────────────────────────────────────────

def pick_best(results: list[SolveResult]) -> SolveResult:
    """Select best result: solved first, then fewest appends, then fewest moves."""
    return min(results, key=lambda r: (not r.solved, r.n_appends, r.n_moves))


# ── Main ────────────────────────────────────────────────────────────

def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Sum of 10 / Number Match / Take Ten — Puzzle Solver',
        epilog='Examples:\n'
               '  python main.py --new --solver greedy\n'
               '  python main.py --seed 42 --count 36 --solver all\n'
               '  python main.py --digits 123456789 --verbose\n',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    grp = parser.add_argument_group('Board setup')
    grp.add_argument('--new', action='store_true', default=False,
                     help='Standard 1-19 game (default)')
    grp.add_argument('--seed', type=int, default=None,
                     help='Random board from seed (digits 1-9)')
    grp.add_argument('--count', type=int, default=27,
                     help='Number of digits for seeded game (default: 27)')
    grp.add_argument('--digits', type=str, default=None,
                     help='Custom board from digit string (e.g., "123456789")')
    grp.add_argument('--width', type=int, default=9,
                     help='Board width (default: 9)')

    grp2 = parser.add_argument_group('Solver')
    grp2.add_argument('--solver', type=str, default='all',
                      choices=list(SOLVER_MAP) + ['all'],
                      help='Solver to use (default: all)')
    grp2.add_argument('--time-limit', type=float, default=30.0,
                      help='Time limit per solver in seconds (default: 30)')
    grp2.add_argument('--beam-width', type=int, default=1000,
                      help='Beam width for beam/hybrid solver (default: 1000)')
    grp2.add_argument('--simulations', type=int, default=200,
                      help='Simulations for MCTS solver (default: 200)')

    grp3 = parser.add_argument_group('Display')
    grp3.add_argument('-v', '--verbose', action='store_true', default=False,
                      help='Show step-by-step solution replay for each solver')
    grp3.add_argument('--analyze', action='store_true', default=False,
                      help='Show board pattern analysis before solving')
    grp3.add_argument('-q', '--quiet', action='store_true', default=False,
                      help='Only show final summary')

    args = parser.parse_args(argv)

    # Build board
    try:
        board = build_board(args)
    except Exception as e:
        print(f'Error creating board: {e}')
        sys.exit(1)

    initial_active = board.n_active

    # Display starting board
    if not args.quiet:
        kind = ('Standard 1-19' if args.seed is None and args.digits is None
                else f'Seed={args.seed}' if args.seed is not None
                else 'Custom')
        print(f'\n  Sum of 10 Solver — {kind}  ({initial_active} digits)')
        print(f'{"─" * 50}')
        print(board.show())
        print_digit_freq(board)

    if args.analyze:
        print_analysis(board)

    # Determine which solvers to run
    names = SOLVER_ORDER if args.solver == 'all' else [args.solver]

    results: list[SolveResult] = []
    for name in names:
        if not args.quiet:
            print(f'\n  Running {name}...', end='', flush=True)
        try:
            solver = SOLVER_MAP[name](args)
            res = solver.solve(board)
        except Exception as e:
            print(f' ERROR: {e}')
            continue
        results.append(res)
        if not args.quiet:
            tag = '✓' if res.solved else '✗'
            print(f' {tag} {res.stats.get("time_s", 0):.2f}s')
        print_result(res, initial_active, quiet=args.quiet)

    if not results:
        print('No solvers produced results.')
        sys.exit(1)

    # Comparison table when running multiple solvers
    if len(results) > 1 and not args.quiet:
        comparison_table(results)

    # Verbose replay for each solver so the user can verify by eye
    if args.verbose and results:
        for result in results:
            print(f'\n── Replay: {result.solver_name} ──')
            replay_solution(board, result)

    sys.exit(0 if any(r.solved for r in results) else 1)


if __name__ == '__main__':
    main()
