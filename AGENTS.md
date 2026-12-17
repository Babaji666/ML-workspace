# ML Workspace contributor instructions

Read [README.md](README.md) and [docs/checkpoints.md](docs/checkpoints.md) before changing the project. Use [docs/development-plan.md](docs/development-plan.md) for scope and stage acceptance criteria.

- Keep development local and proceed one stage at a time. Preserve existing workspaces when changing persisted data.
- Keep the HTTP API as the normal path for writes. Keep training in the user's local Python process.
- Make behavior and documentation changes together. Update the usage guide, API reference, architecture, or operations guide when the corresponding behavior changes. Record durable decisions and their tradeoffs in `docs/decisions/`.
- At each completed stage or meaningful checkpoint, update [docs/checkpoints.md](docs/checkpoints.md). Record the date, delivered behavior, evidence, limitations, and next action. Preserve prior entries. Distinguish automated checks, manual observations, and planned work.
- The owner has requested a Codex project memory update at each completed stage or meaningful checkpoint. When the memory update mechanism is available, add a short handoff note pointing to the current checkpoint. The repository holds the full project history. Keep private datasets, credentials, raw logs, and generated artifacts out of documentation and memory.

Use [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup and verification commands.

For significant implementation or qualification work, load [mlw-engineering-review](.agents/skills/mlw-engineering-review/SKILL.md) before planning or editing. Use its evidence-based self-review, scoring and readiness decision at the checkpoint. [CONTRIBUTING.md](CONTRIBUTING.md) and [the stabilization protocol](docs/stabilization-protocol.md) remain the project policies for engineering and stabilization.
