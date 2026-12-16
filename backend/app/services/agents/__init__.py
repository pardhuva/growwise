"""Four specialist agents and the orchestrator that coordinates them.

- `contracts` holds what each agent receives and returns.
- `model` is the only way an agent reaches the language model.
- `opportunity`, `planning`, `learning` and `interview` are the agents. They know
  nothing about the database or HTTP.
- `context` reads the facts the agents need from the existing services.
- `orchestrator` runs the agents in order, and records how each one ended.

Python decides every status, score, priority and date. The model only writes text.
"""
