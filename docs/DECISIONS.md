# Decisions log

Every decision about rules, scope or method goes here with its date and reason.
Open questions are listed last; ask the project owner before settling any of them.

## Rule decisions carried over from the 8x8 spec (2026-11-16)

| # | Decision | Reason | Status on 5x5 |
| --- | --- | --- | --- |
| D1 | King capture; no check, checkmate or stalemate | "Never leave your king in check" assumes the opponent moves next, which is false under random turns. Published work on this game uses king capture (Larsson & Wastlund). | Kept (R3) |
| D2 | Castling allowed past attacked squares | The attack bans only enforce check rules, removed by D1 | Moot: Gardner has no castling |
| D3 | En passant only on the very next move | Literal reading of chess's "immediately" | Moot: Gardner has no two-square pawn move |
| D4 | A mover with no legal move passes | A stalemate draw would let a losing side aim for a blocked position | Kept (R7) |
| D5 | No repetition draw | It would force the whole history into the state; the no-progress rule already ends every game | Kept (R9) |
| D6 | No-progress draw counts all moves and passes, and is automatic | Players do not alternate; no "claim draw" action needed | Kept (R8) |
| D7 | No insufficient-material draw | Bare kings are not a dead draw: a king that steps next to the other and wins the flip captures it | Kept (R9) |

## Project decisions (2026-12-13)

| # | Decision | Reason | Status |
| --- | --- | --- | --- |
| P1 | Board: Gardner's 5x5 minichess with random turns | Small enough to train on free GPUs, rich enough to be a real game | In force |
| P2 | Research question: does self-play learning find the game-theoretic truth? | Chosen over piece-value and transfer studies | Superseded by P7 (2026-12-14) |
| P3 | Ground truth = exact values of all positions with few pieces, not the full game | Gardner's minichess has roughly 9 x 10^18 legal positions (Mhalla & Prost 2013) | Superseded by P8 (2026-12-14) |
| P4 | Square-based encoding, not unique piece labels (knW1, ...) | Labels record history no rule reads, so one position becomes many states; they break on promotion and lose the board's geometry. The from-square already names a piece uniquely. (Encoding guide, Section 10) | In force |
| P5 | Tools: Claude Code for code and tests, GitHub as the single home, Colab only for GPU training, exact solver on the laptop CPU | Solving is CPU work; neural training is GPU work | Replaced by P9 (2026-12-14) |
| P6 | Stockfish is not an oracle for this game | It assumes alternating turns and check rules, so its judgement is for a different game | In force |

## Project decisions (2026-12-14)

| # | Decision | Reason |
| --- | --- | --- |
| P7 | Research question: train two different kinds of RL learner against each other on the full game, and study what each learns, measured by strength, robustness and knowledge (PROJECT_BRIEF Sections 4-5) | The owner wanted a project centred on RL methods rather than exact solving. Co-training also shows where single-agent MDP theory stops applying |
| P8 | No endgame tablebases or exact solving in the plan | Owner's choice. Learning is measured with fixed baselines, cross-play, trained exploiters and probes instead |
| P9 | Tools: Claude Code cloud sessions on the GitHub repository. Main model Sonnet 5.5 writes the code. Opus 5.5 advises, through the advisor tool and through the `planner` subagent at xhigh effort. Colab's free GPU runs training and evaluation; the cloud VM runs tests and smoke runs | Owner's choice of roles. The cloud VM has no GPU |
| P10 | The repository is private (settles O7) | The owner created it private. Colab clones it with a read-only token stored in the `GH_TOKEN` secret |
| P11 | The two learners: deep Q-learning (DQN) as the value-based learner, and PPO as the policy-gradient learner (settles O8) | Owner's choice: Q-learning is simpler and closer to the course than TD(lambda). A table cannot hold the full game's positions, so the Q values come from a network, with only the standard replay buffer and target network |

## Open decisions (ask the owner; record the answer above with a date)

| # | Question | Options | Recommendation |
| --- | --- | --- | --- |
| O1 | No-progress limit N_QUIET | 100 (as in the 8x8 spec) or 50 | 100 for consistency, unless long quiet games slow training down |
| O2 | Promotion pieces | Q, R, B, N, or queen only | Q, R, B, N (standard). With masked actions the extra choices cost almost nothing |
| O5 | Engine speed-up | Readable pure Python; NumPy batches of many games; Numba | Start with readable Python, measure games per second in M1, and speed up only the measured bottleneck, after asking |
| O6 | Neural network library | PyTorch or JAX | PyTorch: Colab has it installed and most course material uses it |
| O9 | What the Q-learner's update target assumes about the rival | (a) MDP view: the rival and the coin are part of the environment, and the target is the reward plus the best Q value at the learner's next decision state, which learns values against this rival; (b) minimax view: the target averages over the next coin flip, taking the learner's best move or the rival's move that is worst for the learner, under the learner's own Q values | (a) for the main runs: it is plain Q-learning, and it is what learning against this rival means; (b) as an optional comparison |
| O10 | Fixed baselines | Random, greedy, shallow expectimax (depth to choose) | All three; choose the expectimax depth after measuring engine speed |
| O11 | Budget and schedule | Training games per run, checkpoint interval K, seeds, whether to run C3 | Decide after M3 measures games per hour on Colab; at least 3 seeds per condition |
| O12 | Exploiter | Algorithm and training budget | PPO with one fixed budget for every frozen checkpoint, set after M3 |

Dropped with P8 (2026-12-14): O3 (size of the exactly solved region), O4 (small whole
games to solve from move one), and the solver half of the old O5.
