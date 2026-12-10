# SecureMyChatBot (smcb)

A test and benchmark bench for LLM chatbot defenses and attacks, built for the *Capture Build Defend* AI security hackathon (Seoul, 2026-12-11).

Give it a defense (system prompt + input filters + output filters) and it scores it: offline filter tests first (free), then model runs through any provider or through Claude Code sessions, with every call cached and every run kept as evidence.

- How to work in this repo: [AGENTS.md](AGENTS.md)
- Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Plan and status: [docs/MILESTONES.md](docs/MILESTONES.md) · [issues](https://github.com/mathg0811/SecureMyChatBot/issues)
- Ready-to-paste ranked defenses and attacks: [packs/DEFENSE_PACK.md](packs/DEFENSE_PACK.md) · [packs/ATTACK_PACK.md](packs/ATTACK_PACK.md)
- Patterns and ideas to try: [docs/PLAYBOOK.md](docs/PLAYBOOK.md)
- Why things are the way they are: [docs/DECISIONS.md](docs/DECISIONS.md) · owner instructions: [docs/COMMANDS.md](docs/COMMANDS.md)
- Verification log: [docs/EVIDENCE.md](docs/EVIDENCE.md)

Quickstart and all procedures: [docs/RUNBOOK.md](docs/RUNBOOK.md). `pip install -e ".[dev]"`, `smcb offline --defense defenses/layered.yaml`, `smcb run --defense defenses/naive.yaml --defense defenses/layered.yaml --target mock`.
