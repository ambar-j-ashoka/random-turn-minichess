# Random-turn minichess: two learners, one game (undergraduate RL project)

Game: Gardner's 5x5 minichess in which a fair coin, flipped before every move, decides
who makes that move. Question: when two different kinds of RL learner (a value-based
learner and a policy-gradient learner) train against each other, what does each learn,
and do strength, robustness and knowledge tell the same story?

The rules and the decision log below are loaded into every session:

@docs/RULES_5x5.md
@docs/DECISIONS.md

Before planning any milestone, read `docs/PROJECT_BRIEF.md` in full: background,
mathematics, research design, measurements, milestones and conventions.
`docs/reference/` holds the tested 8x8 version of this game (`rtchess.py`, its tests,
and an encoding guide PDF). Treat it as read-only reference.

## Who does what

- **You, the main session (Sonnet 5.5), write the code**: engine, agents, scripts,
  tests and notebooks.
- **`planner` (Opus 5.5 at xhigh effort, `.claude/agents/planner.md`) decides what
  needs to be done.** Use it:
  - before starting each milestone, to draft the plan the owner approves;
  - when choosing between designs, or when a result looks surprising;
  - to review a finished milestone before you report it as done.

  It reads and runs checks but never edits files. It starts fresh each time, so tell it
  the milestone, what has been done, and what you need from it.
- **The advisor tool (Opus 5.5, set in `.claude/settings.json`) helps mid-task.** Consult
  it before committing to an approach, when an error keeps recurring, and before
  declaring a task complete.
- **The owner decides.** If the planner or the advisor suggests changing a rule or
  settling an open decision, put it to the owner as a question; do not act on it.

## Ground rules

- `docs/RULES_5x5.md` is authoritative. Never change a rule or settle an open decision
  without asking the owner; record every decision in `docs/DECISIONS.md` with the date.
- Never state a number (counts, values, timings, results) that was not produced by
  code that ran. Say which script produced it.
- Every feature comes with tests. Run `pytest -q` before each commit. Make small commits
  with clear messages. At the end of each milestone, open a pull request for the owner
  to review and merge.
- The owner is learning: explain each design choice in a sentence or two, prefer
  simple readable code, and ask before adding a heavy dependency.
- Ask before starting any job expected to take more than 10 minutes, and give an
  estimate.
- Checkpoints, logs and other run outputs go in `runs/` or on Google Drive, never in git.
- Do not use Stockfish or python-chess legality for this game: they assume check
  rules and alternating turns. (python-chess is fine inside the filtered cross-check
  described in the brief.)

## Where things run

- **This cloud session:** roughly 4 vCPUs and 16 GB of RAM, and no GPU. Use it for code,
  tests and smoke runs that take minutes, not hours.
- **Google Colab (free GPU): all real training and evaluation runs**, through
  `notebooks/colab_train.ipynb`. The notebook stays thin: it clones the repository,
  installs it, runs the tests and calls scripts. All logic lives in `.py` files.
- **Every run script:**
  - takes `--config` and `--out`;
  - writes its configuration and the git commit next to its checkpoints and metrics;
  - resumes from its last checkpoint if restarted, because Colab sessions end without
    warning;
  - ends by printing a short plain-text summary that the owner can paste back into
    this session.
- When a run is ready for Colab, tell the owner the exact notebook cell to add or
  change, and which branch to set in the notebook.

## Layout (planned)

- `rtmini/`: the package (engine, agents, training, evaluation)
- `tests/`: pytest tests
- `scripts/`: command-line entry points (train, evaluate, summarize)
- `configs/`: run configurations
- `notebooks/`: Colab notebooks
- `docs/`: rules, decisions, brief, reference

## Commands

- Tests: `pytest -q`
- (add each new command here as it is created)

## Status

Current milestone: M0 (orientation). Update this line as milestones finish.
