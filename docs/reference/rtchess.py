"""
rtchess.py -- reference implementation of Random-Turn Chess (RTC).

This file is the executable version of the project doc
"Random-Turn Chess: Rules, States and Actions". Rule numbers (R1-R10) and
design decisions (D1-D7) below refer to that doc.

    R2  Before every move a fair coin decides who makes that move.
    R3  King capture: no check, checkmate or stalemate. Capturing the king wins.
    R4  Castling: king and rook unmoved, squares between empty. No attack test.
    R5  En passant: only on the very next move after the double step.
    R6  Promotion to knight, bishop, rook or queen.
    R7  A mover with no legal move passes.
    R8  100 consecutive moves with no capture and no pawn move: draw.
    R9  No repetition draw, no insufficient-material draw.
    R10 Result +1 (White wins) / 0 (draw) / -1 (Black wins).

Conventions
    Squares   integers 0..63, square = 8*rank + file, so a1 = 0, h1 = 7,
              a8 = 56, h8 = 63 (same numbering as python-chess).
    Pieces    signed integers: +1..+6 = White pawn, knight, bishop, rook,
              queen, king; -1..-6 = the same for Black; 0 = empty square.
    Colors    WHITE = +1, BLACK = -1, so `piece * color > 0` means
              "this piece belongs to `color`".

The formal objects
    Position            s       a state of the game (no side to move)
    (Position, mover)   (s, i)  a decision state: what the mover sees
    legal_moves(s, i)   A(s, i) the action set, never empty
    apply_move(s, i, a)         s' = f(s, i, a) and the outcome
    flip_coin()                 the chance step, i ~ Uniform{WHITE, BLACK}
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WHITE, BLACK = 1, -1
EMPTY, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 0, 1, 2, 3, 4, 5, 6

# Castling rights are a 4-bit integer.
WK, WQ, BK, BQ = 1, 2, 4, 8          # White O-O, White O-O-O, Black O-O, Black O-O-O
ALL_CASTLING = WK | WQ | BK | BQ

NO_PROGRESS_LIMIT = 100              # R8

# Outcomes, scored from White's side (R10). ONGOING means "not terminal".
ONGOING: Optional[int] = None
WHITE_WIN, DRAW, BLACK_WIN = 1, 0, -1

PIECE_LETTERS = {PAWN: "p", KNIGHT: "n", BISHOP: "b", ROOK: "r", QUEEN: "q", KING: "k"}
LETTER_PIECES = {v: k for k, v in PIECE_LETTERS.items()}

KNIGHT_STEPS = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
KING_STEPS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
ROOK_RAYS = [(1, 0), (-1, 0), (0, 1), (0, -1)]
BISHOP_RAYS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
QUEEN_RAYS = ROOK_RAYS + BISHOP_RAYS

PROMOTION_PIECES = (QUEEN, ROOK, BISHOP, KNIGHT)   # R6

PAWN_START_RANK = {WHITE: 1, BLACK: 6}   # rank index 1 = rank 2, 6 = rank 7
PAWN_LAST_RANK = {WHITE: 7, BLACK: 0}
# R5: an en passant square on rank 6 (index 5) was made by a Black double step,
# so only White may capture onto it; rank 3 (index 2) is Black's to use.
EP_CAPTURE_RANK = {WHITE: 5, BLACK: 2}

# R4: right -> (color, king from, king to, rook from, rook to, squares that must be empty)
CASTLING_RULES = {
    WK: (WHITE, 4, 6, 7, 5, (5, 6)),            # e1g1, rook h1f1
    WQ: (WHITE, 4, 2, 0, 3, (1, 2, 3)),         # e1c1, rook a1d1
    BK: (BLACK, 60, 62, 63, 61, (61, 62)),      # e8g8, rook h8f8
    BQ: (BLACK, 60, 58, 56, 59, (57, 58, 59)),  # e8c8, rook a8d8
}

# Rights removed when a move starts or ends on a square: the king's and rooks'
# home squares. (A move ending on a rook's home square captures that rook.)
RIGHTS_LOST_AT = [0] * 64
RIGHTS_LOST_AT[4] = WK | WQ
RIGHTS_LOST_AT[0] = WQ
RIGHTS_LOST_AT[7] = WK
RIGHTS_LOST_AT[60] = BK | BQ
RIGHTS_LOST_AT[56] = BQ
RIGHTS_LOST_AT[63] = BK


# ---------------------------------------------------------------------------
# Squares
# ---------------------------------------------------------------------------

def square(file: int, rank: int) -> int:
    return 8 * rank + file


def file_of(sq: int) -> int:
    return sq & 7


def rank_of(sq: int) -> int:
    return sq >> 3


def square_name(sq: int) -> str:
    return "abcdefgh"[file_of(sq)] + str(rank_of(sq) + 1)


def parse_square(name: str) -> int:
    return square("abcdefgh".index(name[0]), int(name[1]) - 1)


# ---------------------------------------------------------------------------
# State: Position
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Position:
    """A state s of random-turn chess: everything that affects the future,
    and nothing else. There is deliberately NO side-to-move field (R2).

    board     64 signed piece codes, indexed by square.
    castling  4-bit set of remaining castling rights (WK | WQ | BK | BQ).
    ep        en passant target square, or None. Set only by the move that
              was just played (a double pawn step with an opposing pawn
              beside it), valid for one move (R5).
    halfmove  moves since the last capture or pawn move, 0..99 (R8).
    """
    board: tuple
    castling: int
    ep: Optional[int]
    halfmove: int

    # -- text format --------------------------------------------------------
    # RTC-FEN = standard FEN without the side-to-move and fullmove fields:
    #   "<placement> <castling> <ep square> <halfmove>"

    @staticmethod
    def from_fen(fen: str) -> "Position":
        placement, castling_str, ep_str, halfmove_str = fen.split()
        board = [EMPTY] * 64
        for row, rank_text in enumerate(placement.split("/")):
            rank, file = 7 - row, 0
            for ch in rank_text:
                if ch.isdigit():
                    file += int(ch)
                else:
                    color = WHITE if ch.isupper() else BLACK
                    board[square(file, rank)] = color * LETTER_PIECES[ch.lower()]
                    file += 1
        castling = 0
        for ch, bit in (("K", WK), ("Q", WQ), ("k", BK), ("q", BQ)):
            if ch in castling_str:
                castling |= bit
        ep = None if ep_str == "-" else parse_square(ep_str)
        return Position(tuple(board), castling, ep, int(halfmove_str))

    def to_fen(self) -> str:
        rows = []
        for rank in range(7, -1, -1):
            text, empties = "", 0
            for file in range(8):
                p = self.board[square(file, rank)]
                if p == EMPTY:
                    empties += 1
                    continue
                if empties:
                    text, empties = text + str(empties), 0
                letter = PIECE_LETTERS[abs(p)]
                text += letter.upper() if p > 0 else letter
            rows.append(text + (str(empties) if empties else ""))
        castling = "".join(ch for ch, bit in (("K", WK), ("Q", WQ), ("k", BK), ("q", BQ))
                           if self.castling & bit) or "-"
        ep = "-" if self.ep is None else square_name(self.ep)
        return f"{'/'.join(rows)} {castling} {ep} {self.halfmove}"

    def __str__(self) -> str:
        lines = []
        for rank in range(7, -1, -1):
            cells = []
            for file in range(8):
                p = self.board[square(file, rank)]
                if p == EMPTY:
                    cells.append(".")
                else:
                    letter = PIECE_LETTERS[abs(p)]
                    cells.append(letter.upper() if p > 0 else letter)
            lines.append(f"{rank + 1} " + " ".join(cells))
        lines.append("  a b c d e f g h")
        lines.append(f"castling={self.castling:04b} ep={'-' if self.ep is None else square_name(self.ep)} "
                     f"halfmove={self.halfmove}")
        return "\n".join(lines)


START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR KQkq - 0"


def initial_position() -> Position:
    """s0 (R1)."""
    return Position.from_fen(START_FEN)


def validate(pos: Position) -> list[str]:
    """Invariants every non-terminal reachable position satisfies.
    Returns the list of violated invariants (empty list = valid)."""
    errors = []
    b = pos.board
    if len(b) != 64:
        errors.append("board must have 64 squares")
    if b.count(KING) != 1 or b.count(-KING) != 1:
        errors.append("exactly one king per color")
    if any(abs(b[s]) == PAWN for s in list(range(8)) + list(range(56, 64))):
        errors.append("no pawns on rank 1 or rank 8")
    for right, (color, k_from, _, r_from, _, _) in CASTLING_RULES.items():
        if pos.castling & right and (b[k_from] != color * KING or b[r_from] != color * ROOK):
            errors.append(f"castling right {right} needs king and rook on home squares")
    if pos.ep is not None:
        r = rank_of(pos.ep)
        if r not in (2, 5):
            errors.append("ep square must be on rank 3 or rank 6")
        else:
            owner = WHITE if r == 2 else BLACK           # who made the double step
            pawn_sq = pos.ep + 8 * owner                 # where that pawn now stands
            start_sq = pos.ep - 8 * owner                # where it came from
            if b[pos.ep] != EMPTY or b[start_sq] != EMPTY or b[pawn_sq] != owner * PAWN:
                errors.append("ep square must sit behind a pawn that just double-stepped")
            elif not _has_ep_capturer(b, pawn_sq, owner):
                errors.append("ep square is recorded only if an opposing pawn can capture")
    if not 0 <= pos.halfmove < NO_PROGRESS_LIMIT:
        errors.append("halfmove must be in 0..99")
    return errors


# ---------------------------------------------------------------------------
# Actions: Move
# ---------------------------------------------------------------------------

@dataclass(frozen=True, order=True)
class Move:
    """An action a. `frm` and `to` are squares; `promo` is the piece type a
    pawn becomes (KNIGHT..QUEEN) on a promotion, else EMPTY.
    Castling is written as the king's two-square move (e1g1, e1c1, ...).
    PASS is the special action Move(-1, -1)."""
    frm: int
    to: int
    promo: int = EMPTY

    def uci(self) -> str:
        if self == PASS:
            return "pass"
        suffix = PIECE_LETTERS[self.promo] if self.promo else ""
        return square_name(self.frm) + square_name(self.to) + suffix

    @staticmethod
    def from_uci(text: str) -> "Move":
        if text == "pass":
            return PASS
        promo = LETTER_PIECES[text[4]] if len(text) == 5 else EMPTY
        return Move(parse_square(text[:2]), parse_square(text[2:4]), promo)

    def __repr__(self) -> str:
        return f"Move({self.uci()})"


PASS = Move(-1, -1)


def legal_moves(pos: Position, mover: int) -> list[Move]:
    """A(s, i): every move `mover` may make in `pos`.

    Under king capture (R3) this is the set of pseudo-legal chess moves:
    nothing is removed for king safety. The list is never empty: if there is
    no move, it is [PASS] (R7)."""
    b = pos.board
    moves: list[Move] = []
    for s in range(64):
        p = b[s]
        if p * mover <= 0:                     # empty, or the opponent's piece
            continue
        kind = abs(p)
        if kind == PAWN:
            _pawn_moves(pos, mover, s, moves)
        elif kind == KNIGHT:
            _step_moves(b, mover, s, KNIGHT_STEPS, moves)
        elif kind == BISHOP:
            _ray_moves(b, mover, s, BISHOP_RAYS, moves)
        elif kind == ROOK:
            _ray_moves(b, mover, s, ROOK_RAYS, moves)
        elif kind == QUEEN:
            _ray_moves(b, mover, s, QUEEN_RAYS, moves)
        else:  # KING
            _step_moves(b, mover, s, KING_STEPS, moves)
            _castling_moves(pos, mover, s, moves)
    return moves or [PASS]


def _step_moves(b, mover, s, steps, moves):
    """Knight and king: one jump; the target must be empty or the opponent's
    (the opponent's king included, R3)."""
    f, r = file_of(s), rank_of(s)
    for df, dr in steps:
        f2, r2 = f + df, r + dr
        if 0 <= f2 < 8 and 0 <= r2 < 8:
            t = square(f2, r2)
            if b[t] * mover <= 0:
                moves.append(Move(s, t))


def _ray_moves(b, mover, s, rays, moves):
    """Bishop, rook, queen: slide until blocked; may capture the first
    opposing piece on the ray, never jump over a piece."""
    f, r = file_of(s), rank_of(s)
    for df, dr in rays:
        f2, r2 = f + df, r + dr
        while 0 <= f2 < 8 and 0 <= r2 < 8:
            t = square(f2, r2)
            if b[t] == EMPTY:
                moves.append(Move(s, t))
            else:
                if b[t] * mover < 0:
                    moves.append(Move(s, t))
                break
            f2, r2 = f2 + df, r2 + dr


def _add_pawn_move(s, t, mover, moves):
    if rank_of(t) == PAWN_LAST_RANK[mover]:
        for promo in PROMOTION_PIECES:         # R6: four distinct actions
            moves.append(Move(s, t, promo))
    else:
        moves.append(Move(s, t))


def _pawn_moves(pos, mover, s, moves):
    b = pos.board
    f, r = file_of(s), rank_of(s)
    r1 = r + mover                             # one rank forward (never off-board:
    one = square(f, r1)                        # pawns never stand on their last rank)
    if b[one] == EMPTY:                        # single step
        _add_pawn_move(s, one, mover, moves)
        if r == PAWN_START_RANK[mover]:        # double step from the start rank
            two = square(f, r + 2 * mover)
            if b[two] == EMPTY:
                moves.append(Move(s, two))
    for df in (-1, 1):                         # diagonal captures
        f2 = f + df
        if not 0 <= f2 < 8:
            continue
        t = square(f2, r1)
        if b[t] * mover < 0:
            _add_pawn_move(s, t, mover, moves)
        elif (t == pos.ep                                  # R5: en passant
              and rank_of(t) == EP_CAPTURE_RANK[mover]     # made by the opponent
              and b[t - 8 * mover] == -mover * PAWN):      # the pawn is there
            moves.append(Move(s, t))


def _castling_moves(pos, mover, s, moves):
    """R4: right still held, king and rook on their home squares, squares
    between them empty. No test of attacked squares (D2)."""
    b = pos.board
    for right, (color, k_from, k_to, r_from, _, between) in CASTLING_RULES.items():
        if (color == mover and s == k_from and pos.castling & right
                and b[r_from] == mover * ROOK
                and all(b[x] == EMPTY for x in between)):
            moves.append(Move(k_from, k_to))


# ---------------------------------------------------------------------------
# Transition: f(s, i, a)
# ---------------------------------------------------------------------------

def apply_move(pos: Position, mover: int, move: Move) -> tuple[Position, Optional[int]]:
    """s' = f(s, i, a): the position after `mover` plays `move`, and the
    outcome (ONGOING, WHITE_WIN, DRAW or BLACK_WIN).

    Deterministic. Assumes `move` is in legal_moves(pos, mover); the
    environment below checks that. The coin for the next move is NOT part of
    this function: it is drawn afterwards, independently (R2)."""
    if move == PASS:                                       # R7
        halfmove = pos.halfmove + 1
        nxt = Position(pos.board, pos.castling, None, halfmove)
        return nxt, (DRAW if halfmove >= NO_PROGRESS_LIMIT else ONGOING)

    b = list(pos.board)
    piece = b[move.frm]
    kind = abs(piece)
    captured = b[move.to]

    # En passant: the captured pawn is beside the moving pawn, not on `to`.
    if (kind == PAWN and move.to == pos.ep and captured == EMPTY
            and file_of(move.frm) != file_of(move.to)):
        victim = move.to - 8 * mover
        captured = b[victim]
        b[victim] = EMPTY

    b[move.to] = mover * move.promo if move.promo else piece
    b[move.frm] = EMPTY

    # Castling: the king moved two squares, so move the rook as well.
    if kind == KING and abs(move.to - move.frm) == 2:
        if move.to > move.frm:                             # king side
            rook_from, rook_to = move.frm + 3, move.frm + 1
        else:                                              # queen side
            rook_from, rook_to = move.frm - 4, move.frm - 1
        b[rook_to], b[rook_from] = b[rook_from], EMPTY

    castling = pos.castling & ~RIGHTS_LOST_AT[move.frm] & ~RIGHTS_LOST_AT[move.to]
    ep = None
    if kind == PAWN and abs(move.to - move.frm) == 16 and _has_ep_capturer(b, move.to, mover):
        ep = (move.frm + move.to) // 2
    halfmove = 0 if (kind == PAWN or captured != EMPTY) else pos.halfmove + 1

    nxt = Position(tuple(b), castling, ep, halfmove)
    if abs(captured) == KING:                              # R3
        return nxt, (WHITE_WIN if mover == WHITE else BLACK_WIN)
    if halfmove >= NO_PROGRESS_LIMIT:                      # R8
        return nxt, DRAW
    return nxt, ONGOING


def _has_ep_capturer(b, landing: int, mover: int) -> bool:
    """True if an opposing pawn stands right beside the square a pawn just
    double-stepped to. The ep square is recorded only then, so two positions
    differ in `ep` only when that actually changes the available moves."""
    f = file_of(landing)
    return any(0 <= f + df < 8 and b[landing + df] == -mover * PAWN for df in (-1, 1))


def flip_coin(rng: random.Random) -> int:
    """The chance step (R2): WHITE or BLACK with probability 1/2 each."""
    return WHITE if rng.random() < 0.5 else BLACK


# ---------------------------------------------------------------------------
# Environment (the RL interface)
# ---------------------------------------------------------------------------

class RandomTurnChess:
    """One game of random-turn chess.

    The observation is the decision state (position, mover). Rewards are 0
    until the end, then the result from White's side (R10); Black's reward is
    the negative. Typical loop:

        env = RandomTurnChess(seed=0)
        pos, mover = env.reset()
        done = False
        while not done:
            move = choose(pos, mover, env.legal_moves())
            pos, mover, reward, done = env.step(move)
    """

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.position: Position = initial_position()
        self.mover: Optional[int] = None
        self.outcome: Optional[int] = ONGOING
        self.ply = 0

    def reset(self) -> tuple[Position, int]:
        self.position = initial_position()
        self.outcome = ONGOING
        self.ply = 0
        self.mover = flip_coin(self.rng)
        return self.position, self.mover

    def legal_moves(self) -> list[Move]:
        return legal_moves(self.position, self.mover)

    def step(self, move: Move) -> tuple[Position, Optional[int], float, bool]:
        """Play `move` for the current mover. Returns
        (next position, next mover or None if the game ended, reward for White, done)."""
        if self.mover is None or self.outcome is not ONGOING:
            raise RuntimeError("game is over; call reset()")
        if move not in self.legal_moves():
            raise ValueError(f"{move} is not legal for {'White' if self.mover == WHITE else 'Black'}")
        self.position, self.outcome = apply_move(self.position, self.mover, move)
        self.ply += 1
        done = self.outcome is not ONGOING
        reward = float(self.outcome) if done else 0.0
        self.mover = None if done else flip_coin(self.rng)
        return self.position, self.mover, reward, done


# ---------------------------------------------------------------------------
# Fixed-size encodings for neural networks
# ---------------------------------------------------------------------------

# Action index: one slot for every (from, to, promotion) triple plus PASS.
# index = (from * 64 + to) * 5 + promo_slot, promo_slot 0 = none, 1..4 = N, B, R, Q.
# Most indices are never legal; use legal_action_mask().
PROMO_SLOT = {EMPTY: 0, KNIGHT: 1, BISHOP: 2, ROOK: 3, QUEEN: 4}
SLOT_PROMO = {v: k for k, v in PROMO_SLOT.items()}
PASS_INDEX = 64 * 64 * 5           # 20480
N_ACTIONS = PASS_INDEX + 1         # 20481


def move_to_index(move: Move) -> int:
    if move == PASS:
        return PASS_INDEX
    return (move.frm * 64 + move.to) * 5 + PROMO_SLOT[move.promo]


def index_to_move(index: int) -> Move:
    if index == PASS_INDEX:
        return PASS
    pair, slot = divmod(index, 5)
    frm, to = divmod(pair, 64)
    return Move(frm, to, SLOT_PROMO[slot])


def legal_action_mask(pos: Position, mover: int):
    """Boolean vector of length N_ACTIONS: True where the action is legal."""
    import numpy as np
    mask = np.zeros(N_ACTIONS, dtype=bool)
    for m in legal_moves(pos, mover):
        mask[move_to_index(m)] = True
    return mask


POSITION_PLANES = 18   # 12 piece planes + 4 castling + 1 ep + 1 halfmove
DECISION_PLANES = 19   # the above + 1 mover plane


def encode_position(pos: Position):
    """s as a float32 array of shape (18, 8, 8); [plane, rank, file].
    Planes 0-5: White P N B R Q K. 6-11: Black P N B R Q K.
    12-15: castling rights WK WQ BK BQ (all ones if held). 16: ep square
    (one-hot). 17: halfmove / 100 everywhere. Use for afterstate values V(s)."""
    import numpy as np
    x = np.zeros((POSITION_PLANES, 8, 8), dtype=np.float32)
    for s, p in enumerate(pos.board):
        if p != EMPTY:
            plane = (abs(p) - 1) + (0 if p > 0 else 6)
            x[plane, rank_of(s), file_of(s)] = 1.0
    for i, bit in enumerate((WK, WQ, BK, BQ)):
        if pos.castling & bit:
            x[12 + i] = 1.0
    if pos.ep is not None:
        x[16, rank_of(pos.ep), file_of(pos.ep)] = 1.0
    x[17] = pos.halfmove / NO_PROGRESS_LIMIT
    return x


def encode_decision_state(pos: Position, mover: int):
    """(s, i) as a float32 array of shape (19, 8, 8): encode_position(s)
    plus plane 18 = 1 if White is to move, 0 if Black. Use for policies and Q."""
    import numpy as np
    x = np.zeros((DECISION_PLANES, 8, 8), dtype=np.float32)
    x[:POSITION_PLANES] = encode_position(pos)
    x[18] = 1.0 if mover == WHITE else 0.0
    return x


# ---------------------------------------------------------------------------
# Perft: counts move sequences, for regression testing move generation
# ---------------------------------------------------------------------------

def perft(pos: Position, depth: int) -> int:
    """Number of (coin result, move) sequences of length `depth` from `pos`.
    Each ply branches over BOTH movers and all their moves; a sequence that
    ends the game early counts as one leaf."""
    if depth == 0:
        return 1
    total = 0
    for mover in (WHITE, BLACK):
        for m in legal_moves(pos, mover):
            nxt, outcome = apply_move(pos, mover, m)
            total += 1 if outcome is not ONGOING else perft(nxt, depth - 1)
    return total


if __name__ == "__main__":
    env = RandomTurnChess(seed=1)
    pos, mover = env.reset()
    done, reward = False, 0.0
    while not done:
        move = env.rng.choice(env.legal_moves())
        pos, mover, reward, done = env.step(move)
    print(pos)
    print(f"random game over after {env.ply} moves, result for White: {reward:+.0f}")
