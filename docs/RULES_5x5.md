# Rules of random-turn Gardner minichess (authoritative spec)

This file is the single source of truth for the game. Code must match it, and tests
must check every rule. Do not change a rule without the project owner's explicit OK;
record any change in `docs/DECISIONS.md`.

The game is Gardner's 5x5 minichess with one change: a fair coin, flipped before
every move, decides who makes that move. It adapts the 8x8 random-turn chess spec
whose tested implementation is in `docs/reference/rtchess.py` (rule numbers R1-R10
match that spec where possible).

## Board and notation

- Files a-e, ranks 1-5. Square index `sq = 5 * rank + file` with file a = 0 and
  rank 1 = 0, so a1 = 0, e1 = 4, a2 = 5, e5 = 24.
- Pieces are signed integers as in the 8x8 code: +1..+6 = White pawn, knight,
  bishop, rook, queen, king; -1..-6 = the same for Black; 0 = empty.
- Colors: WHITE = +1, BLACK = -1.

## The rules

R1. **Setup.** White: Ra1 Nb1 Bc1 Qd1 Ke1, pawns a2-e2. Black: Ra5 Nb5 Bc5 Qd5 Ke5,
    pawns a4-e4. (This is chess's start with the three king-side pieces removed and
    the board cut to 5x5.) Text form: `rnbqk/ppppp/5/PPPPP/RNBQK 0`.

R2. **Who moves.** Before every move, a fair coin is flipped, independent of
    everything before. Heads: White makes the next move; tails: Black. Both players
    see the result before the move is chosen. This includes the first move, so
    either player may move several times in a row.

R3. **King capture, no check.** There is no check, checkmate or stalemate. Any move
    allowed by the piece-movement rules is legal, including moving the king onto an
    attacked square or leaving it attacked. Capturing the opponent's king ends the
    game at once, and the capturer wins.

R4. **No castling.** (Gardner's rules.)

R5. **Pawns.** A pawn moves one square straight forward onto an empty square, and
    captures one square diagonally forward. There is **no two-square first move and
    therefore no en passant.** (Gardner's rules.)

R6. **Promotion.** A pawn reaching the last rank (rank 5 for White, rank 1 for
    Black), by moving or capturing, must become a queen, rook, bishop or knight of
    its own color, as its player chooses. Each choice is a separate action.
    *(Open decision O2: Q/R/B/N, or queen only.)*

R7. **No legal move.** If the player who won the flip has no legal move, they pass.
    The board is unchanged, the no-progress count goes up by one, and the coin is
    flipped again.

R8. **No-progress draw.** If N_QUIET consecutive moves (counting both players' moves
    and passes) contain no capture and no pawn move, the game ends at once in a draw.
    Default N_QUIET = 100. *(Open decision O1: 100 or 50.)*

R9. **No other draws.** No threefold repetition, no insufficient-material rule, no
    draw by agreement.

R10. **Result.** White win = +1, draw = 0, Black win = -1, from White's side.
     Black's result is the negative: the game is zero-sum.

## States

- **Position** `s = (board, h)`: the 25 piece codes and the no-progress count
  h in {0, ..., N_QUIET - 1}. Nothing else is needed: there is no side to move (R2),
  no castling rights (R4) and no en passant square (R5). The 8x8 spec needed both;
  this game does not.
- **Decision state** `(s, i)`: the position plus the coin result i in {WHITE, BLACK}.
  It is what the mover sees and what a policy pi(a | s, i) takes as input.
- **Terminal**: the game ends right after a move that captures a king (the capturer
  wins) or that makes h reach N_QUIET (draw).
- **Validity invariants** (every non-terminal reachable position): exactly one king
  of each color; no pawn on rank 1 or rank 5; 0 <= h < N_QUIET. Kings may stand
  side by side and either may be attacked.

## Actions

- An action is `Move(frm, to, promo)` with squares 0..24 and promo in
  {none, N, B, R, Q}, or the special action `PASS`.
- `A(s, i)` = every move for player i that follows the piece-movement rules, with no
  king-safety filter (pseudo-legal moves), with one action per promotion choice.
  If that set is empty, `A(s, i) = {PASS}`. Both A(s, WHITE) and A(s, BLACK) exist
  in every position; the coin decides which applies.
- Suggested fixed action index for networks:
  `index = (frm * 25 + to) * 5 + slot`, slot 0 = no promotion, 1-4 = N, B, R, Q;
  `PASS = 3125`; 3126 indices in all, masked to the legal ones.

## Transition f(s, i, a)

For a move from x to y: remove any piece on y (if it is the opposing king, the mover
wins); put the moving piece (or the promotion piece) on y and empty x; set h = 0 if
the move was a capture or a pawn move, otherwise h + 1; if h reaches N_QUIET the game
is a draw. For PASS: board unchanged, h + 1, same draw check. The next coin flip is
not part of f: it happens afterwards, independently.

## Facts that follow from the rules (each should have a test)

1. **Color-flip symmetry.** Mirroring the board top to bottom (rank r -> 4 - r) and
   swapping colors maps A(s, WHITE) onto A(flip(s), BLACK), and the exact value
   satisfies V(flip(s)) = -V(s). The start position is its own flip, so its value is
   exactly 0.
2. **Left-right symmetry.** Mirroring files (f -> 4 - f) preserves the rules (there
   is no castling), so V(mirror(s)) = V(s). The start position itself is not
   left-right symmetric (queen on d, king on e).
3. **Acyclicity.** Every quiet move (no capture, no pawn move, or a pass) raises h by
   one. Every progress move (capture or pawn move) resets h to 0 and strictly lowers
   the potential Phi = (number of pieces, number of pawns, total pawn steps still
   possible), compared lexicographically. So the graph of positions has no cycles,
   and exact values can be computed by backward induction with no iteration to
   convergence.
4. **Game length.** There are at most 19 captures (18 non-king pieces, then a king)
   and at most 30 pawn moves (10 pawns, 3 steps each), so at most 49 progress moves,
   each preceded by at most N_QUIET - 1 quiet moves. Every game ends within
   49 x N_QUIET moves (4,900 for N_QUIET = 100).
5. **Bellman equation.** For non-terminal s, with V = result at terminal states:
   V(s) = 1/2 * max_{a in A(s,W)} V(f(s,W,a)) + 1/2 * min_{b in A(s,B)} V(f(s,B,b)).
   Optimal policies are deterministic and depend only on the current decision state.
