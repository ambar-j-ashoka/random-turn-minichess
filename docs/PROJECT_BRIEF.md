# Project brief: self-play learning in random-turn Gardner minichess

This brief hands over everything settled before coding started, in a long planning
conversation between the project owner (an undergraduate taking an RL course) and
Claude. Read it in full before planning any milestone. The rules themselves are in
`RULES_5x5.md`; decisions and open questions are in `DECISIONS.md`.

The owner is here to learn as well as to build. Explain design choices briefly,
prefer simple code that a student can read, and never present a number that was not
produced by code that ran.

---

## 1. How we got here

1. **Theory first.** Going from single-agent RL to a two-player game turns the
   opponent into part of the environment. The right model is a Markov game
   (stochastic game). In the zero-sum case it has a value and optimal stationary
   policies (Shapley 1953).
2. **The setting.** Zero-sum, perfect information, and a coin flip before every move
   decides who moves. This is the friendliest case: optimal policies need no
   randomization, and the Bellman equation is half max plus half min.
3. **8x8 random-turn chess first.** A full rules spec (king capture, pass when stuck,
   no-progress draw) and a tested reference implementation were written:
   `docs/reference/rtchess.py` with 24 tests, including a move-generation cross-check
   against python-chess on about 6,800 positions and perft counts. An encoding guide
   (`docs/reference/rtchess_encoding_guide.pdf`) explains the state planes and action
   indices, and why unique piece labels such as `knW1` were rejected.
4. **Why 5x5.** On 8x8 nothing is known about exact values, so "my agent improved"
   can only mean "it beats its older self". The owner chose Gardner's 5x5 minichess
   so that exact answers exist for part of the game.
5. **Correction that shapes the plan.** The full 5x5 game cannot be solved exactly:
   Gardner's minichess has roughly 9 x 10^18 legal positions, and even its ordinary
   alternating version has only been weakly solved, i.e. proved a draw from the start
   (Mhalla & Prost 2013, arXiv:1307.7118). The exact ground truth is therefore every
   position with few pieces, in any arrangement (Section 4).
6. **Research question chosen:** does self-play find the truth?

## 2. The game in one paragraph

Gardner minichess on a 5x5 board (White Ra1 Nb1 Bc1 Qd1 Ke1, pawns a2-e2; Black
mirrored on ranks 5 and 4), with no castling, no two-square pawn move and no en
passant. A fair coin before every move decides who moves; both players see it first.
No check: capturing the king wins. A player with no move passes. N_QUIET consecutive
moves without a capture or pawn move is a draw. Result +1/0/-1 for White. Full spec:
`RULES_5x5.md`.

## 3. The mathematics

**Markov game.** A two-player stochastic game is (S, A1, A2, P, r1, r2, gamma).
Ours is zero-sum (r2 = -r1), turn-based (at each decision state only one player's
action matters), has perfect information, and has gamma = 1 because every game ends.

**States.** Position s = (board, h). Decision state (s, i) with i in {WHITE, BLACK}
from the coin. Terminal states carry the result.

**Afterstates.** The position after a move and before the next coin flip is an
afterstate (Sutton & Barto 6.8). Learn V(position); the coin winner chooses the move
whose resulting position is best for them. Action values follow: Q(s, i, a) = V(f(s, i, a)).

**Bellman equation** (V from White's point of view, V = result at terminal states):

    V(s) = 1/2 * max_{a in A(s,W)} V(f(s,W,a)) + 1/2 * min_{b in A(s,B)} V(f(s,B,b))

**Consequences.**
- Optimal policies are deterministic and depend only on the decision state.
- V(start) = 0 exactly, because flipping the board top to bottom and swapping colors
  maps the start position to itself and negates every value.
- V(mirror(s)) = V(s) for the left-right mirror (no castling breaks that symmetry).
- The position graph has no cycles (RULES fact 3), so exact values come from backward
  induction with no iteration to convergence.
- Every game ends within 49 x N_QUIET moves.

**Best response and exploitability.** Fix a policy pi for one side. The other side's
best response is an ordinary MDP; solving it gives the most pi can lose. Exploitability
= V(start) minus pi's worst-case value (for the side pi plays). It is 0 exactly at
an optimal policy. On solved material it can be computed exactly with the solver.

## 4. What can be solved exactly

Board arrangements reachable from Gardner's material by captures and promotions,
counted by number of pieces including both kings (computed during planning; re-derive
and check):

| Pieces | Material signatures | Boards (cumulative) | One float32 layer |
| --- | --- | --- | --- |
| up to 3 | 11 | 128 thousand | under 1 MB |
| up to 4 | 66 | 13.0 million | 52 MB |
| up to 5 | 286 | 839 million | 3.4 GB |
| up to 6 | 1,001 | 38.8 billion | 155 GB (out of reach) |

Examples: K+Q vs K has 13,800 boards; K+R vs K+N has 303,600. The starting material
alone has about 8.2 x 10^15 boards.

**Solver design (proposal; discuss before building).**
- Every quiet move raises h by one; every progress move (capture or pawn move) resets h
  to 0 and strictly lowers Phi = (pieces, pawns, pawn steps left). So:
  - Process *progress classes* (material signature plus pawn placement) in order of
    increasing Phi. Pawnless signatures are a single class each.
  - Within a class, compute layer h = N_QUIET - 1 first (any quiet move there draws),
    then h - 1, down to 0. A quiet move from layer h lands in layer h + 1 of the same
    class; a progress move lands in layer 0 of an already-solved class.
  - Memory: two layers of the current class plus the h = 0 layer of solved classes.
    Time: N_QUIET sweeps per class. N_QUIET costs time, not memory.
- Use symmetry to halve or quarter storage if needed: V(flip(s)) = -V(s) (swaps the
  colors of the signature) and V(mirror(s)) = V(s).
- Verify: on two or three small classes, compare against a separate naive value
  iteration over all (board, h) run to convergence; check both symmetries; check a few
  positions by hand.
- Best response to a frozen agent: same sweep with the agent's side replaced by the
  expectation over its policy.

## 5. Research plan

**Question.** When agents learn this game purely from self-play, do their values and
move choices converge to the exact solution? If not, how do they fail: bias, cycling,
or getting stuck?

**Experiment 1: small worlds with full truth.**
- Single material classes (for example K+Q vs K, K+R vs K, K+R vs K+N, K+P vs K) and
  one or two small whole games solved from move one (open decision O4).
- Agent A1, tabular afterstate TD learning. Target averages the coin exactly
  (Expected-Sarsa style): 1/2 * max over White's moves + 1/2 * min over Black's moves.
  Tabular convergence theory applies (Littman & Szepesvari 1996).
- Track over training: value error against V*, move regret, exact exploitability.
  At least 3 seeds per setting.

**Experiment 2: neural learning and the full game.**
- Agent A2, a neural afterstate value network trained by TD(lambda) self-play, the
  TD-Gammon recipe (Tesauro 1995; Sutton & Barto 16.1). Backgammon has the same
  structure: two players, zero-sum, perfect information, chance.
- Train first on all positions with up to 4 (or 5) pieces, measured against the truth;
  then on the full game from the start position.
- On the full game: value error on small-material positions reached in play; V(start)
  should approach 0; head-to-head strength against fixed baselines (random, greedy
  material, shallow expectimax using the tablebase) with paired games (same coin
  sequence, colors swapped); optionally a learned exploiter as a lower bound on
  exploitability (Timbers et al. 2022).

**Optional comparisons:** Monte Carlo tree search with exact chance nodes; a
policy-gradient or PPO agent; AlphaZero-style search plus network. Only after A1 and A2
work.

## 6. Encodings for 5x5 (proposed, adapting the 8x8 guide)

- Square index `sq = 5 * rank + file` (a1 = 0, e5 = 24); signed piece codes as in 8x8.
- `Position(board: tuple of 25 ints, h: int)`, frozen dataclass; decision state
  `(position, mover)`. Text form: `rnbqk/ppppp/5/PPPPP/RNBQK 0`.
- Network input: 12 piece planes + 1 plane of h / N_QUIET = 13 x 5 x 5 for V(position);
  add a mover plane (14 x 5 x 5) for policies and Q. The 8x8 castling and en passant
  planes disappear.
- Action index `(frm * 25 + to) * 5 + slot` (slot 0 none, 1-4 = N, B, R, Q),
  PASS = 3125, 3126 indices, masked to legal moves.

## 7. Milestones and what "done" means

**M0. Orientation.** Read the docs, summarize them back, settle open decisions with
the owner, make sure `.gitignore` exists, set up the package and test layout.

**M1. Engine.** `Position`, `Move`, `legal_moves`, `apply_move`, environment class,
encodings. Done when these tests pass:
- one or more tests per rule R1-R10 on hand-built positions;
- cross-check: embed the 5x5 position in squares a1-e5 of an empty 8x8 board, generate
  moves with `docs/reference/rtchess.py` (castling none, ep none), drop moves whose
  target is outside a1-e5 and two-square pawn moves, and treat a White pawn move onto
  rank 5 as the four 5x5 promotion moves; the sets must match on thousands of
  positions from random games, for both movers;
- perft counts from the start for depths 1-3, computed two ways, then frozen;
- validity invariants hold after every move of at least 300 random games;
- color-flip and left-right symmetry of the move sets;
- acyclicity: every quiet move raises h by one and every progress move lowers Phi.

**M2. Exact solver.** Up to 3 pieces in Python, then up to 4 (and possibly 5) in
Numba or C. Tablebases saved under `data/` (not in git). Verified as in Section 4.
Report value distributions per signature.

**M3. Tabular self-play (Experiment 1).** Learning curves of value error, regret and
exploitability against the truth.

**M4. Neural TD(lambda) (Experiment 2).** Training scripts run on Colab through a thin
notebook; checkpoints on Google Drive.

**M5. Evaluation and write-up.** Figures, tables and a short report of findings.

## 8. Engineering conventions

- Python 3.10+, NumPy, pytest; PyTorch for networks; Numba or C for the solver.
- Package code in `rtmini/`, tests in `tests/`, command-line scripts in `scripts/`,
  Colab notebooks in `notebooks/`.
- Large artifacts (tablebases, checkpoints, logs) in `data/` and `runs/`, never in git.
- Fixed random seeds; every experiment writes its configuration next to its results.
- Notebooks only clone, install and call scripts; all logic is in `.py` files.
- Do not use python-chess or Stockfish to decide legality or value in this game: they
  implement check rules and alternating turns. python-chess is fine for the
  cross-check above, with the same filtering.

## 9. Reading list (core)

- Sutton & Barto, *Reinforcement Learning: An Introduction*, 2nd ed.: 3.1-3.6, 4.1-4.4,
  5.1-5.4, 6.1-6.6, 6.8 (afterstates), 9.1-9.3, 12.1-12.2, 16.1 (TD-Gammon), 8.10-8.11 (MCTS).
- Albrecht, Christianos & Schafer, *Multi-Agent Reinforcement Learning* (2024):
  3.1, 3.3, 4.1-4.4, 5.1-5.5, 6.1-6.3.1, 9.8.
- Shapley (1953), *Stochastic Games*; Littman (1994), *Markov games as a framework for
  multi-agent RL*; Littman & Szepesvari (1996), *A generalized reinforcement-learning model*.
- Tesauro (1995), *Temporal difference learning and TD-Gammon*.
- Mhalla & Prost (2013), *Gardner's minichess variant is solved*.
- Larsson & Wastlund, *Endgames in bidding chess* (exact random-turn chess endgames).
- Timbers et al. (2022), *Approximate exploitability: learning a best response*.
