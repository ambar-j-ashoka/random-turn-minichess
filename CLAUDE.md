# Random-turn minichess (undergraduate RL project)

Game: Gardner's 5x5 minichess in which a fair coin, flipped before every move, decides
who makes that move. Question: does self-play learning converge to the exact
game-theoretic values? Ground truth comes from exactly solving every position with
few pieces; the full game is too large to solve.

The rules and the decision log below are loaded into every session:

@docs/RULES_5x5.md
@docs/DECISIONS.md

Before planning any milestone, read `docs/PROJECT_BRIEF.md` in full: background,
mathematics, solver design, research plan, milestones and conventions.
`docs/reference/` holds the tested 8x8 version of this game (`rtchess.py`, its tests,
and an encoding guide PDF). Treat it as read-only reference.

## Ground rules

- `docs/RULES_5x5.md` is authoritative. Never change a rule or settle an open decision
  without asking the owner; record every decision in `docs/DECISIONS.md` with the date.
- Never state a number (counts, values, timings, results) that was not produced by
  code that ran. Say which script produced it.
- Every feature comes with tests. Run `pytest -q` before each commit. Small commits
  with clear messages; push at the end of each milestone.
- The owner is learning: explain each design choice in a sentence or two, prefer
  simple readable code, and ask before adding a heavy dependency.
- Ask before starting any job expected to take more than 10 minutes, and give an
  estimate.
- Tablebases, checkpoints and logs go in `data/` or `runs/`, never in git.
- Colab notebooks stay thin: clone the repo, install, call scripts. Logic lives in
  `.py` files. The exact solver runs on the laptop CPU, not on Colab.
- Do not use Stockfish or python-chess legality for this game: they assume check
  rules and alternating turns. (python-chess is fine inside the filtered cross-check
  described in the brief.)

## Layout (planned)

- `rtmini/`: the package (engine, solver, agents, evaluation)
- `tests/`: pytest tests
- `scripts/`: command-line entry points (solve, train, evaluate)
- `notebooks/`: Colab notebooks
- `docs/`: rules, decisions, brief, reference

## Commands

- Tests: `pytest -q`
- (add each new command here as it is created)

## Status

Current milestone: M0 (orientation), then M1 (engine). Update this line as
milestones finish.
