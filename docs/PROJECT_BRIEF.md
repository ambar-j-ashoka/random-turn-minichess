# Project brief: two learners, one game

**Co-training reinforcement learning agents in random-turn Gardner minichess**

This brief hands over everything settled before coding started, in a long planning
conversation between the project owner (an undergraduate taking an RL course) and
Claude. Read it in full before planning any milestone. The rules themselves are in
`RULES_5x5.md`; decisions and open questions are in `DECISIONS.md`.

The owner is here to learn as well as to build. Explain design choices briefly, prefer
simple code that a student can read, and never present a number that was not produced
by code that ran.

---

## 1. How we got here

1. **Theory first.** Going from single-agent RL to a two-player game turns the opponent
   into part of the environment. The right model is a Markov game (stochastic game). In
   the zero-sum case it has a value and optimal stationary policies (Shapley 1953).
2. **The setting.** Zero-sum, perfect information, and a coin flip before every move
   decides who moves. Optimal policies need no randomization, and the Bellman equation
   is half max plus half min.
3. **8x8 random-turn chess first.** A full rules spec (king capture, pass when stuck,
   no-progress draw) and a tested reference implementation were written:
   `docs/reference/rtchess.py` with 24 tests, including a move-generation cross-check
   against python-chess and perft counts. An encoding guide
   (`docs/reference/rtchess_encoding_guide.pdf`) explains the state planes and action
   indices, and why unique piece labels such as `knW1` were rejected.
4. **Why 5x5.** The owner chose Gardner's 5x5 minichess: shorter games and smaller
   networks, which matters when training on free Colab GPUs.
5. **First research question (2026-12-13), now superseded.** "Does self-play converge to
   the exact game-theoretic values?", with exact solutions of few-piece positions as
   ground truth. The full game cannot be solved: Gardner's minichess has roughly
   9 x 10^18 legal positions (Mhalla & Prost 2013, arXiv:1307.7118).
6. **Revised question (2026-12-14).** The owner wanted a project centred on RL methods
   rather than on exact solving. The new design trains two different kinds of learner
   against each other on the full game and asks what "learning the game" means, measured
   in several ways. Endgame tablebases are no longer part of the plan (DECISIONS P7, P8).

## 2. The game in one paragraph

Gardner minichess on a 5x5 board (White Ra1 Nb1 Bc1 Qd1 Ke1, pawns a2-e2; Black mirrored
on ranks 5 and 4), with no castling, no two-square pawn move and no en passant. A fair
coin before every move decides who moves; both players see it first. No check:
capturing the king wins. A player with no move passes. N_QUIET consecutive moves without
a capture or pawn move is a draw. Result +1/0/-1 for White. Full spec: `RULES_5x5.md`.

## 3. The mathematics

**Markov game.** A two-player stochastic game is (S, A1, A2, P, r1, r2, gamma). Ours is
zero-sum (r2 = -r1), turn-based (at each decision state only one player's action
matters), has perfect information, and has gamma = 1 because every game ends.

**States.** Position s = (board, h). Decision state (s, i) with i in {WHITE, BLACK} from
the coin. Terminal states carry the result.

**Afterstates.** The position after a move and before the next coin flip is an
afterstate (Sutton & Barto 6.8). A learner could estimate V(position) and use the coin's
known odds exactly. Our value-based learner keeps to textbook Q-learning instead (P11):
it learns a value for each move in each decision state and does not use this structure.

**Bellman equation of the game** (V from White's point of view, V = result at terminal
states):

    V(s) = 1/2 * max_{a in A(s,W)} V(f(s,W,a)) + 1/2 * min_{b in A(s,B)} V(f(s,B,b))

Consequences: optimal policies are deterministic and depend only on the decision state;
V(start) = 0 exactly by the colour-flip symmetry (RULES fact 1); V(mirror(s)) = V(s); the
position graph has no cycles; every game ends within 49 x N_QUIET moves.

**Fixing one player gives an MDP.** If one side plays a frozen policy mu, the other side
faces an ordinary single-agent MDP: the coin and mu become part of the environment's
transition dynamics, as the dealer is in blackjack (Sutton & Barto, Example 5.1). For an
agent playing White, the min over Black's moves is replaced by the average under mu:

    V_mu(s) = 1/2 * max_{a in A(s,W)} V_mu(f(s,W,a)) + 1/2 * sum_b mu(b|s,B) V_mu(f(s,B,b))

All the textbook single-agent results apply to this case. It covers training against
fixed baselines and training an exploiter against a frozen agent (Section 5).

**Co-training is not an MDP.** When both sides learn, each one's environment changes
whenever the other updates. The single-agent convergence guarantees no longer apply, and
a pair of learners can improve, stall, forget, or cycle (A finds a weakness in B, B fixes
it and opens another, and an old weakness of A's returns). Finding out which of these
happens is part of the research question.

**Best response and exploitability.** The best response to a frozen policy pi is the
optimal policy of the MDP above. The exploitability of pi is the expected score of its
best response against it, with colours played equally often. Because V(start) = 0, this
is 0 for an optimal policy and positive for any other. The full game is far too large
to compute best responses exactly, so we train a fresh RL exploiter against the frozen
pi; the exploiter's score is a lower bound on pi's exploitability (Timbers et al. 2022).

**Non-transitivity.** In a zero-sum game, "A beats B and B beats C" does not imply "A
beats C". A matrix of results between agents splits into a transitive part (one rating
per agent explains it) and a cyclic part (rock-paper-scissors structure) (Balduzzi et al.
2019). How much cyclic structure appears during training is one of our measurements.

## 4. Research question and design

**Question.** When two different kinds of RL learner train against each other in
random-turn minichess, what does each learn, and do different measures of "learning"
agree?

- **Q1. Progress.** Does co-training improve steadily, or do the learners forget or cycle?
- **Q2. Strength versus robustness.** Does an agent that scores well against fixed
  opponents also resist an exploiter trained specifically against it?
- **Q3. Knowledge.** What does each agent come to believe about the game (piece values,
  the worth of winning the coin, king safety), and do the two learners agree?
- **Q4. Rival versus mirror.** Does training against a different kind of learner give
  different results from self-play against a copy of oneself?

**Training conditions** (equal budgets of training games; at least 3 seeds each):

- **C0. Warm-up (sanity check).** Each learner trains against the fixed baselines only.
  This is an MDP, so it should learn; if it doesn't, fix it before anything else.
- **C1. Co-training.** Learner Q against learner P, both updating.
- **C2. Self-play controls.** Q against a copy of itself; P against a copy of itself.
- **C3. (optional) Opponent pool.** Each learner trains against a mix of the rival's
  past checkpoints instead of only its latest version, a standard remedy for cycling
  (compare fictitious play and PSRO, Lanctot et al. 2017).

**The two learners** (decided 2026-12-14, P11):

- **Q, value-based: deep Q-learning (DQN).** Q-learning, kept as simple as the full game
  allows (Watkins & Dayan 1992; Sutton & Barto 6.5; Mnih et al. 2015).
  - **The network.** A table cannot hold the full game's positions, so a network
    estimates Q(decision state, move). Its outputs cover the 3126 action indices, masked
    to the legal moves, and its input includes the mover plane.
  - **Acting.** When it wins the coin it plays the legal move with the highest Q value,
    epsilon-greedily during training.
  - **Training.** Use the two standard DQN parts: a replay buffer and a target network.
    Plain Q-learning with a network needs them to stay stable. Add no later extras
    (double, dueling or prioritized replay) unless a measured problem calls for one.
  - **Open question.** What its update target assumes about the rival is open
    decision O9.
  - **Risk.** Q-learning with a network combines function approximation, bootstrapping
    and off-policy updates: the "deadly triad", which can make values diverge (Sutton &
    Barto 11.3). The replay buffer and target network are the standard guards, and
    condition C0 checks that it learns at all.
- **P, policy-gradient.** A PPO actor-critic (Schulman et al. 2017; advantages by GAE,
  Schulman et al. 2016). The policy head is a categorical distribution over the 3126
  action indices, masked to the legal moves; the input includes the mover plane; the
  critic estimates the value of the decision state.

Why this pair: Q-learning learns the value of each move and acts greedily on it,
learning off-policy from replayed games. PPO learns a policy directly from its own recent
games, on-policy. Value-based versus policy-gradient is the central contrast of an RL
course.

**Fixed baselines** (O10):

- **Random:** uniform over legal moves.
- **Greedy:** captures the king if it can, otherwise the most valuable piece it can
  capture, otherwise plays a random move.
- **Expectimax:** a shallow search over its own move, the coin flip and either player's
  reply, scoring leaves by material (pawn 1, knight 3, bishop 3, rook 5, queen 9). Choose
  the depth after measuring engine speed.

**Colours.** Every pairing plays both colours equally often. A network can see every
position from the mover's side by applying the colour flip (RULES fact 1), so one
network serves both colours; decide this in M3.

## 5. Measuring learning

All evaluations use frozen checkpoints saved every K training games (K is part of O11).

**Strength.**

- **Score against each fixed baseline**, from paired games. A pair plays the same
  pre-drawn sequence of coin flips twice, with colours swapped, which cancels much of
  the coin's luck. Report the mean score (in [-1, 1]) with a 95% confidence interval.
- **Ratings.** Fit Bradley-Terry (or Elo) ratings to all games among checkpoints and
  baselines, anchored at random = 0.

**Progress and cycling.**

- **Cross-play matrix:** every checkpoint of every lineage against every other, in paired
  games. From it, read off:
  - whether each new checkpoint beats all earlier ones;
  - forgetting: a later checkpoint losing to an earlier one that it used to beat;
  - the size of the cyclic part of the matrix relative to the transitive part
    (Balduzzi et al. 2019; Czarnecki et al. 2020).

**Robustness.**

- **Exploiters.** For selected checkpoints, freeze the agent and train a fresh exploiter
  against it, using one algorithm and one training budget for every checkpoint (O12).
  Report the exploiter's final paired score: higher means more exploitable. Comparing
  this with strength answers Q2.

**Knowledge (probes).** Draw a fixed probe set of positions from games of all agents and
baselines, save it once, and reuse it for every checkpoint.

- **Learned piece values.** Regress each agent's position values (Q's best-move value,
  max over a of Q(s, a), and P's critic) on the material difference per piece type;
  report the values relative to a pawn.
- **Worth of the coin.** How much an agent thinks winning the next flip is worth in a
  position:
  - for Q: its best move's value now, minus its best move's value after the rival's
    most damaging move (the rival moves first, then Q);
  - for P: the critic's value with itself to move minus with the rival to move.
  
  Study how this changes with material and with king exposure.
- **King safety.** How often an agent leaves its own king capturable in one move. Under
  random turns, one lost coin flip then loses the game.
- **Agreement.** How often Q and P choose the same move in the same decision states, and
  the rank correlation of their position values.

These are measurements, not predictions: nothing is known yet about what they will show.

## 6. Where things run

- **Claude Code cloud session:** code, tests and short smoke runs. The VM has roughly
  4 vCPUs and 16 GB of RAM, and no GPU.
- **Google Colab (free tier):** all real training and evaluation runs, through
  `notebooks/colab_train.ipynb`. A GPU is available when Colab has one free, and sessions
  end without warning, so every run checkpoints often and resumes from its last
  checkpoint.
- **The main engineering risk is simulation speed.** Move generation and game play run
  on the CPU in Python; the GPU only speeds up the networks. Measure games per second in
  M1 and again in M3. If it is too slow, play many games at once in batches (NumPy) or
  compile the hot path (Numba), after asking the owner (O5).

## 7. Encodings for 5x5 (proposed, adapting the 8x8 guide)

- Square index `sq = 5 * rank + file` (a1 = 0, e5 = 24); signed piece codes as in 8x8.
- `Position(board: tuple of 25 ints, h: int)`, frozen dataclass; decision state
  `(position, mover)`. Text form: `rnbqk/ppppp/5/PPPPP/RNBQK 0`.
- Network input for both learners: 12 piece planes + 1 plane of h / N_QUIET + 1 mover
  plane = 14 x 5 x 5. The 8x8 castling and en passant planes disappear.
- Action index `(frm * 25 + to) * 5 + slot` (slot 0 none, 1-4 = N, B, R, Q),
  PASS = 3125, 3126 indices, masked to legal moves.

## 8. Milestones and what "done" means

**M0. Orientation.**

- Read the docs and summarize them back to the owner.
- Settle the open decisions with the owner, one at a time, recording each with its date.
- Set up the package skeleton (`rtmini/`, `tests/`, `scripts/`, `configs/`) and
  `pyproject.toml`.
- Add a SessionStart hook that installs the package in cloud sessions only (it checks
  `CLAUDE_CODE_REMOTE`).
- Make the Colab notebook work end to end.
- Done when `pytest -q` passes in the cloud session and the owner has run the notebook
  to the end on a Colab GPU runtime.

**M1. Engine.** `Position`, `Move`, `legal_moves`, `apply_move`, an environment class, and
the encodings. Done when these tests pass:

- **Rules:** one or more tests per rule R1-R10, on hand-built positions.
- **Cross-check against the 8x8 code:**
  - embed the 5x5 position in squares a1-e5 of an empty 8x8 board;
  - generate moves with `docs/reference/rtchess.py` (no castling, no en passant);
  - drop moves whose target is outside a1-e5, and two-square pawn moves;
  - treat a pawn move onto the last rank as the four 5x5 promotion moves;
  - the move sets must match on thousands of positions from random games, for both
    movers.
- **Perft:** counts from the start for depths 1-3, computed two ways, then frozen.
- **Invariants:** the validity invariants hold after every move of at least 300 random
  games.
- **Symmetry:** colour-flip and left-right symmetry of the move sets.
- **Acyclicity:** every quiet move raises h by one, and every progress move lowers Phi.
- **Speed:** a script measures random-play games per second and reports the figure.

**M2. Baselines and evaluation harness.**

- **Contents:**
  - the random, greedy and expectimax agents;
  - a match runner for paired games with pre-drawn coin sequences;
  - the rating fit;
  - the cross-play matrix;
  - the probe-set generator.
- **Done when:**
  - tests show that the two games of a pair use the same coin sequence with colours
    swapped;
  - every result can be reproduced from its seed;
  - the rating fit recovers known strengths on synthetic data;
  - a baseline round-robin has been run and reported, whatever it shows.

**M3. The two learners.**

- Build Q and P, run short smoke tests in the cloud session, then run condition C0 on
  Colab.
- Done when:
  - checkpoint and resume are tested;
  - each learner's score against the random baseline has risen clearly above its
    starting score, with confidence intervals that do not overlap.

**M4. Co-training runs.** Run conditions C1 and C2 (and C3 if time allows) on Colab,
with checkpoints on Google Drive.

**M5. Evaluation.** Strength, cross-play matrices, exploiters and probes for every
condition and seed.

**M6. Write-up.** Figures, tables and a short report of the findings.

## 9. Engineering conventions

- Python 3.10+, NumPy and pytest; PyTorch for networks (O6).
- Package code in `rtmini/`, tests in `tests/`, command-line scripts in `scripts/`, run
  configurations in `configs/`, Colab notebooks in `notebooks/`.
- Every run script takes `--config` and `--out`. It writes its configuration and the git
  commit next to its checkpoints and metrics, resumes from its last checkpoint if
  restarted, and ends by printing a short plain-text summary for the owner to paste
  back into Claude Code.
- Checkpoints, logs and other run outputs go in `runs/` or on Google Drive, never in git.
- Fixed random seeds for everything, including the coin sequences.
- Notebooks only clone, install and call scripts; all logic is in `.py` files.
- Do not use python-chess or Stockfish to decide legality or value in this game: they
  implement check rules and alternating turns. python-chess is fine for the M1
  cross-check, with the same filtering.

## 10. Reading list (core)

- Sutton & Barto, *Reinforcement Learning: An Introduction*, 2nd ed.:
  - basics: 3.1-3.6, 4.1-4.4, 5.1-5.4, 6.1-6.6 (Q-learning is 6.5);
  - afterstates: 6.8;
  - function approximation: 9.1-9.3;
  - the deadly triad: 11.3;
  - policy gradients: 13.1-13.5;
  - DQN on Atari: 16.5.
- Albrecht, Christianos & Schafer, *Multi-Agent Reinforcement Learning* (2024): 3.1, 3.3,
  4.1-4.4, 5.1-5.5, 6.1-6.3.1, 9.8.
- **Foundations of Markov games:**
  - Shapley (1953), *Stochastic Games*;
  - Littman (1994), *Markov games as a framework for multi-agent reinforcement learning*.
- **The two learners:**
  - Watkins & Dayan (1992), *Q-learning*;
  - Mnih et al. (2015), *Human-level control through deep reinforcement learning*;
  - Schulman et al. (2017), *Proximal Policy Optimization Algorithms*;
  - Schulman et al. (2016), *High-Dimensional Continuous Control Using Generalized
    Advantage Estimation*.
- **Self-play, populations and cycling:**
  - Lanctot et al. (2017), *A Unified Game-Theoretic Approach to Multiagent Reinforcement
    Learning*;
  - Balduzzi et al. (2019), *Open-ended Learning in Symmetric Zero-sum Games*;
  - Czarnecki et al. (2020), *Real World Games Look Like Spinning Tops*.
- **Exploitability:** Timbers et al. (2022), *Approximate Exploitability: Learning a Best
  Response*.
- **Random-turn games:**
  - Mhalla & Prost (2013), *Gardner's minichess variant is solved*;
  - Larsson & Wastlund, *Endgames in bidding chess* (exact random-turn chess endgames).
