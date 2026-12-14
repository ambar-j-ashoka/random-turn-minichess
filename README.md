# Random-turn minichess: two learners, one game

An undergraduate reinforcement learning project. The game is Gardner's 5x5 minichess
with one change: a fair coin, flipped before every move, decides who moves. Two
different kinds of RL learner, a value-based TD(lambda) learner and a PPO policy-gradient
learner, train against each other on the full game. The question is what each learns,
and whether strength against fixed opponents, robustness against trained exploiters, and
the knowledge each agent forms tell the same story.

- Rules: [docs/RULES_5x5.md](docs/RULES_5x5.md)
- Decisions and open questions: [docs/DECISIONS.md](docs/DECISIONS.md)
- Background, maths, research design and milestones: [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md)
- Reference 8x8 implementation and encoding guide: [docs/reference/](docs/reference/)
- Colab notebook for GPU runs: [notebooks/colab_train.ipynb](notebooks/colab_train.ipynb)
- Claude Code setup: [CLAUDE.md](CLAUDE.md), [.claude/settings.json](.claude/settings.json)
  and [.claude/agents/planner.md](.claude/agents/planner.md)

Run the tests with `pytest -q`.
