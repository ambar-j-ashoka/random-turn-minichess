# Random-turn minichess

An undergraduate reinforcement learning project. The game is Gardner's 5x5 minichess
with one change: a fair coin, flipped before every move, decides who moves. The
question is whether agents that learn by playing against themselves converge to the
exact game-theoretic values, which we compute for every position with few pieces.

- Rules: [docs/RULES_5x5.md](docs/RULES_5x5.md)
- Decisions and open questions: [docs/DECISIONS.md](docs/DECISIONS.md)
- Background, maths and plan: [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md)
- Reference 8x8 implementation and encoding guide: [docs/reference/](docs/reference/)
- Colab notebook for GPU training: [notebooks/colab_train.ipynb](notebooks/colab_train.ipynb)

Run the tests with `pytest -q`.
