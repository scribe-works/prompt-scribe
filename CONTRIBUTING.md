# Contributing to Prompt Scribe

Thank you for your interest in **Prompt Scribe**!

## Development Workflow
1. Fork and clone the repository.
2. Read the project standards in [`docs/en/development/DESIGN_GUIDELINES.md`](docs/en/development/DESIGN_GUIDELINES.md) and [`docs/en/development/ARCHITECTURE.md`](docs/en/development/ARCHITECTURE.md).
3. Install dependencies and run checks with `uv`:
   ```bash
   uv sync
   uv run pytest -v
   uv run ruff check src tests
   uv run mypy src
   ```
4. Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
