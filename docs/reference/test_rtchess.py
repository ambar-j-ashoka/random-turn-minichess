"""Tests for rtchess.py. Run with:  pytest -q test_rtchess.py

Three kinds of test:
  1. One or more tests per rule R1-R10, on hand-built positions.
  2. Move generation cross-checked against python-chess (an independent,
     widely used library) on thousands of random positions.
  3. Random games played to the end, checking every position's invariants.
"""

import random

import pytest

from rtchess import (
    BLACK, BLACK_WIN, BK, BQ, DRAW, N_ACTIONS, ONGOING, PASS, PASS_INDEX, WHITE,
    WHITE_WIN, WK, WQ, KING, Move, Position, RandomTurnChess, apply_move,
    encode_decision_state, encode_position, index_to_move, initial_position,
    legal_action_mask, legal_moves, move_to_index, parse_square, perft, validate,
)


def moves_uci(pos, mover):
    return sorted(m.uci() for m in legal_moves(pos, mover))


def play(pos, mover, uci):
    return apply_move(pos, mover, Move.from_uci(uci))


# --------------------------------------------------------------------------
# R1 setup, R2 coin
# --------------------------------------------------------------------------

def test_initial_position_is_valid_and_symmetric():
    pos = initial_position()
    assert validate(pos) == []
    assert pos.castling == WK | WQ | BK | BQ and pos.ep is None and pos.halfmove == 0
    assert len(legal_moves(pos, WHITE)) == 20
    assert len(legal_moves(pos, BLACK)) == 20


def test_coin_is_fair_and_either_side_can_move_twice():
    env = RandomTurnChess(seed=123)
    movers = []
    for _ in range(4000):
        _, mover = env.reset()
        movers.append(mover)
    share_white = movers.count(WHITE) / len(movers)
    assert 0.47 < share_white < 0.53
    # The same player may move twice in a row: legal_moves works for either
    # side in any position, and nothing in the state records who moved last.
    pos, _ = play(initial_position(), WHITE, "e2e4")
    assert "d2d4" in moves_uci(pos, WHITE)


# --------------------------------------------------------------------------
# R3 king capture
# --------------------------------------------------------------------------

def test_king_may_move_into_attack_and_kings_may_touch():
    pos = Position.from_fen("8/8/8/8/8/3q4/8/3K3k - - 0")
    assert "d1d2" in moves_uci(pos, WHITE)            # d2 is attacked by the queen
    pos = Position.from_fen("8/8/8/8/8/8/8/k1K5 - - 0")
    assert "c1b1" in moves_uci(pos, WHITE)            # next to the black king


def test_capturing_the_king_ends_the_game():
    pos = Position.from_fen("4k3/8/8/8/8/8/8/4Q2K - - 0")
    assert "e1e8" in moves_uci(pos, WHITE)
    _, outcome = play(pos, WHITE, "e1e8")
    assert outcome == WHITE_WIN
    pos = Position.from_fen("4k3/8/8/8/8/8/3p4/4K3 - - 0")
    _, outcome = play(pos, BLACK, "d2e1q")            # a promoting capture of the king
    assert outcome == BLACK_WIN


def test_leaving_own_king_attacked_is_allowed():
    # White's king is attacked by the rook on e8; White may still play a3.
    pos = Position.from_fen("k3r3/8/8/8/8/8/P7/4K3 - - 0")
    assert "a2a3" in moves_uci(pos, WHITE)


# --------------------------------------------------------------------------
# R4 castling
# --------------------------------------------------------------------------

def test_castling_both_sides_and_rook_moves():
    pos = Position.from_fen("r3k2r/8/8/8/8/8/8/R3K2R KQkq - 0")
    for uci, mover in (("e1g1", WHITE), ("e1c1", WHITE), ("e8g8", BLACK), ("e8c8", BLACK)):
        assert uci in moves_uci(pos, mover)
    after, _ = play(pos, WHITE, "e1g1")
    assert after.to_fen() == "r3k2r/8/8/8/8/8/8/R4RK1 kq - 1"
    after, _ = play(pos, BLACK, "e8c8")
    assert after.to_fen() == "2kr3r/8/8/8/8/8/8/R3K2R KQ - 1"


def test_castling_ignores_attacked_squares():
    # Black rook on f8 attacks f1, which the king crosses (D2: still allowed).
    pos = Position.from_fen("k4r2/8/8/8/8/8/8/4K2R K - 0")
    assert "e1g1" in moves_uci(pos, WHITE)


def test_castling_needs_empty_squares():
    pos = Position.from_fen("r3k2r/8/8/8/8/8/8/RN2K2R KQkq - 0")
    assert "e1c1" not in moves_uci(pos, WHITE)
    assert "e1g1" in moves_uci(pos, WHITE)


def test_castling_rights_are_lost_correctly():
    pos = Position.from_fen("r3k2r/8/8/8/8/8/1b6/R3K2R KQkq - 0")
    after, _ = play(pos, BLACK, "b2a1")               # rook captured on a1
    assert after.castling == WK | BK | BQ
    after, _ = play(pos, WHITE, "h1h5")               # rook leaves h1
    assert after.castling == WQ | BK | BQ
    after, _ = play(pos, WHITE, "e1f1")               # king moves
    assert after.castling == BK | BQ


# --------------------------------------------------------------------------
# R5 en passant
# --------------------------------------------------------------------------

def test_en_passant_on_the_very_next_move():
    pos = Position.from_fen("4k3/3p4/8/4P3/8/8/8/4K3 - - 0")
    pos, _ = play(pos, BLACK, "d7d5")
    assert pos.ep == parse_square("d6")
    assert "e5d6" in moves_uci(pos, WHITE)
    after, _ = play(pos, WHITE, "e5d6")
    assert after.to_fen() == "4k3/8/3P4/8/8/8/8/4K3 - - 0"   # the d5 pawn is gone


def test_en_passant_lapses_if_the_same_player_moves_again():
    pos = Position.from_fen("4k3/3p4/8/4P3/8/8/8/4K3 - - 0")
    pos, _ = play(pos, BLACK, "d7d5")
    pos, _ = play(pos, BLACK, "e8f8")                 # Black won the flip again
    assert pos.ep is None
    assert "e5d6" not in moves_uci(pos, WHITE)


def test_a_player_cannot_use_their_own_en_passant_square():
    pos = Position.from_fen("4k3/8/8/8/3p4/8/3PP3/4K3 - - 0")
    pos, _ = play(pos, WHITE, "e2e4")
    assert pos.ep == parse_square("e3")
    assert "d2e3" not in moves_uci(pos, WHITE)        # White moves again: no "capture"
    assert "d4e3" in moves_uci(pos, BLACK)            # Black may capture en passant


def test_ep_square_recorded_only_when_a_capture_is_possible():
    pos, _ = play(initial_position(), WHITE, "e2e4")
    assert pos.ep is None                             # no black pawn beside e4


# --------------------------------------------------------------------------
# R6 promotion
# --------------------------------------------------------------------------

def test_promotion_gives_four_actions():
    pos = Position.from_fen("1r5k/P7/8/8/8/8/8/K7 - - 0")
    ms = moves_uci(pos, WHITE)
    for uci in ("a7a8q", "a7a8r", "a7a8b", "a7a8n", "a7b8q", "a7b8r", "a7b8b", "a7b8n"):
        assert uci in ms
    assert "a7a8" not in ms                           # promotion is compulsory
    after, _ = play(pos, WHITE, "a7b8n")
    assert after.to_fen() == "1N5k/8/8/8/8/8/8/K7 - - 0"


# --------------------------------------------------------------------------
# R7 pass
# --------------------------------------------------------------------------

STUCK_WHITE = "k7/8/8/8/7p/4p1pP/4P1PR/5BRK - - 7"


def test_a_player_with_no_move_passes():
    pos = Position.from_fen(STUCK_WHITE)
    assert validate(pos) == []
    assert legal_moves(pos, WHITE) == [PASS]
    assert PASS not in legal_moves(pos, BLACK)
    after, outcome = apply_move(pos, WHITE, PASS)
    assert outcome is ONGOING
    assert after.board == pos.board and after.ep is None and after.halfmove == 8


# --------------------------------------------------------------------------
# R8 no-progress draw, R9 no other draws
# --------------------------------------------------------------------------

def test_hundredth_quiet_move_draws():
    pos = Position.from_fen("4k3/8/8/8/8/8/P7/4K3 - - 99")
    _, outcome = play(pos, WHITE, "e1f1")             # quiet move number 100
    assert outcome == DRAW
    after, outcome = play(pos, WHITE, "a2a3")         # pawn move resets the count
    assert outcome is ONGOING and after.halfmove == 0
    _, outcome = apply_move(Position.from_fen(STUCK_WHITE.replace(" 7", " 99")), WHITE, PASS)
    assert outcome == DRAW


def test_bare_kings_are_not_a_draw():
    pos = Position.from_fen("8/8/8/8/8/8/8/kK6 - - 0")
    _, outcome = play(pos, WHITE, "b1a1")
    assert outcome == WHITE_WIN


# --------------------------------------------------------------------------
# Encodings
# --------------------------------------------------------------------------

def test_action_index_is_a_bijection_on_legal_moves():
    rng = random.Random(7)
    seen = set()
    for pos, mover in random_positions(rng, games=40):
        for m in legal_moves(pos, mover):
            i = move_to_index(m)
            assert 0 <= i < N_ACTIONS and index_to_move(i) == m
            seen.add(i)
        mask = legal_action_mask(pos, mover)
        assert mask.sum() == len(legal_moves(pos, mover))
    assert move_to_index(PASS) == PASS_INDEX and index_to_move(PASS_INDEX) == PASS


def test_tensor_shapes():
    pos = initial_position()
    assert encode_position(pos).shape == (18, 8, 8)
    x = encode_decision_state(pos, BLACK)
    assert x.shape == (19, 8, 8) and x[18].sum() == 0
    assert x[:12].sum() == 32                         # 32 pieces on the board


# --------------------------------------------------------------------------
# Cross-check against python-chess
# --------------------------------------------------------------------------

def random_positions(rng, games):
    """Positions (and a mover) met along random games, with both movers."""
    out = []
    env = RandomTurnChess(seed=rng.randrange(10**9))
    for _ in range(games):
        pos, mover = env.reset()
        done = False
        while not done:
            out.append((pos, WHITE))
            out.append((pos, BLACK))
            pos, mover, _, done = env.step(rng.choice(env.legal_moves()))
    return out


def to_python_chess(pos, mover):
    import chess
    board = chess.Board(None)
    for sq, p in enumerate(pos.board):
        if p:
            board.set_piece_at(sq, chess.Piece(abs(p), p > 0))
    board.turn = mover == WHITE
    fen_castling = "".join(c for c, bit in (("K", WK), ("Q", WQ), ("k", BK), ("q", BQ))
                           if pos.castling & bit) or "-"
    board.set_castling_fen(fen_castling)
    board.ep_square = pos.ep
    return board


def test_move_generation_matches_python_chess():
    """Our A(s, i) equals python-chess's pseudo-legal moves (king safety is
    ignored by both), except castling, where python-chess forbids castling
    out of or through check and we do not (D2). Castling is tested above."""
    chess = pytest.importorskip("chess")
    rng = random.Random(2026)
    checked = 0
    for pos, mover in random_positions(rng, games=60):
        ours = {m.uci() for m in legal_moves(pos, mover)
                if m != PASS and not (abs(pos.board[m.frm]) == KING and abs(m.to - m.frm) == 2)}
        board = to_python_chess(pos, mover)
        theirs = {m.uci() for m in board.pseudo_legal_moves if not board.is_castling(m)}
        assert ours == theirs, (pos.to_fen(), mover, ours ^ theirs)
        checked += 1
    assert checked > 1000


def test_perft_matches_python_chess():
    """Count all (coin, move) sequences of length 1-3 two independent ways."""
    chess = pytest.importorskip("chess")

    def perft_pc(board, depth):
        if depth == 0:
            return 1
        total = 0
        for turn in (chess.WHITE, chess.BLACK):
            board.turn = turn
            for m in list(board.pseudo_legal_moves):
                captures_king = board.piece_type_at(m.to_square) == chess.KING
                board.push(m)
                total += 1 if captures_king else perft_pc(board, depth - 1)
                board.pop()
                board.turn = turn
        return total

    start = chess.Board()
    for depth in (1, 2, 3):
        assert perft(initial_position(), depth) == perft_pc(start.copy(), depth)


PERFT_START = {1: 40, 2: 1690, 3: 75456}   # regression values (see test above)


def test_perft_regression_values():
    for depth, expected in PERFT_START.items():
        assert perft(initial_position(), depth) == expected


# --------------------------------------------------------------------------
# Whole games
# --------------------------------------------------------------------------

def test_random_games_keep_invariants_and_end():
    rng = random.Random(99)
    env = RandomTurnChess(seed=99)
    results = {WHITE_WIN: 0, DRAW: 0, BLACK_WIN: 0}
    for _ in range(300):
        pos, mover = env.reset()
        done = False
        while not done:
            assert validate(pos) == [], pos.to_fen()
            pos, mover, reward, done = env.step(rng.choice(env.legal_moves()))
            assert env.ply < 13_000                   # Section 5 bound
        results[int(reward)] += 1
    assert sum(results.values()) == 300


def test_mirror_symmetry():
    """Swapping colors and flipping the board maps A(s, White) onto A(s', Black)."""
    def mirror_sq(sq):
        return sq ^ 56                                # same file, rank 8 - rank

    def mirror(pos):
        board = [0] * 64
        for sq, p in enumerate(pos.board):
            board[mirror_sq(sq)] = -p
        c = pos.castling
        castling = ((c & WK) and BK) | ((c & WQ) and BQ) | ((c & BK) and WK) | ((c & BQ) and WQ)
        ep = None if pos.ep is None else mirror_sq(pos.ep)
        return Position(tuple(board), castling, ep, pos.halfmove)

    rng = random.Random(5)
    for pos, mover in random_positions(rng, games=20)[::7]:
        ours = {(mirror_sq(m.frm), mirror_sq(m.to), m.promo) if m != PASS else "pass"
                for m in legal_moves(pos, mover)}
        theirs = {(m.frm, m.to, m.promo) if m != PASS else "pass"
                  for m in legal_moves(mirror(pos), -mover)}
        assert ours == theirs
