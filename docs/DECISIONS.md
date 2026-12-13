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

| # | Decision | Reason |
| --- | --- | --- |
| P1 | Board: Gardner's 5x5 minichess with random turns | Small enough for exact answers on reduced material, rich enough to be a real game |
| P2 | Research question: does self-play learning find the game-theoretic truth? | Chosen over piece-value and transfer studies; it uses exact solutions as ground truth |
| P3 | Ground truth = exact values of all positions with few pieces, not the full game | Gardner's minichess has roughly 9 x 10^18 legal positions (Mhalla & Prost 2013). Positions with up to 4 pieces: about 13 million boards; up to 5: about 840 million; up to 6: about 39 billion (out of reach) |
| P4 | Square-based encoding, not unique piece labels (knW1, ...) | Labels record history no rule reads, so one position becomes many states; they break on promotion and lose the board's geometry. The from-square already names a piece uniquely. (Encoding guide, Section 10) |
| P5 | Tools: Claude Code for code and tests, GitHub as the single home, Colab only for GPU training, exact solver on the laptop CPU | Solving is branch-heavy CPU and memory work; neural training is GPU work |
| P6 | Stockfish is not an oracle for this game | It assumes alternating turns and check rules, so its judgement is for a different game |

## Open decisions (ask the owner; record the answer above with a date)

| # | Question | Options | Recommendation |
| --- | --- | --- | --- |
| O1 | No-progress limit N_QUIET | 100 (as in the 8x8 spec) or 50 | 100 for consistency, unless solver time becomes the bottleneck (time scales with N_QUIET; memory does not) |
| O2 | Promotion pieces | Q, R, B, N, or queen only | Q, R, B, N (standard). Queen-only shrinks tablebases if needed |
| O3 | Size of the exactly solved region | Up to 4 pieces (minutes), up to 5 (hours, compiled code) | Do 4 first; decide on 5 after measuring solver speed |
| O4 | Small whole games to solve from move one | e.g. K+R vs K+R, K+N vs K+N, K+P vs K+P on Gardner home squares | Pick one or two as fully solved test beds for self-play |
| O5 | Solver implementation | Pure Python + NumPy, Numba, or C | Python prototype for up to 3 pieces, then Numba (or C) |
| O6 | Neural network library | PyTorch or JAX | PyTorch |
| O7 | Repository visibility | Public or private | Owner's choice; private needs a token in Colab |
