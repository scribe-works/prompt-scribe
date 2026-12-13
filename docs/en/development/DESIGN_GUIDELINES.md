# Prompt Scribe Design & Development Guidelines

## 1. Core & Scope
- **Root Hygiene:** Keep the repository root clean (`README.md`, `CONTRIBUTING.md`, `LICENSE`, `.gitignore`, `pyproject.toml`). Keep specs in `spec/` and agent contracts in `skills/prompt-scribe/SKILL.md`.
- **Zero-Knowledge Public Code:** Never commit personal paths, private prompts, or tokens into the engine repository.
- **Encoding & Language:** All public code, CLI output, and docs must be in English and saved as **UTF-8 without BOM**.

## 2. Architecture & CLI Invariants
- **Short CLI Flags:** Every CLI option must expose a single-letter short flag (e.g., `-g`, `-f`, `-p`, `-c`, `-w`) alongside its long form.
- **Separation of Concerns:** `cli.py` (entrypoint) -> `composer.py` (pure composition logic) -> `inkscribe.ui` (console output). Never duplicate UI logic locally.
- **Minimal Dependencies:** Shift ATX headings via deterministic line-by-line parsing without reformatting the rest of the Markdown document.
- **Dual Modes:** Support both declarative `assembly` steps and `jinja2` templates with recursive `{{ var }}` substitution.

## 3. Testing & Quality
- Cover both composition modes, variable overrides, and `fit_headings` edge cases in `tests/`.
- Run `uv run pytest`, `uv run ruff check src tests`, and `uv run mypy src` before every release tag.

## 4. Versioning & PyPI Publishing
- Use atomic **Conventional Commits** and **SemVer** tags (`v0.2.0`).
- Releases are built with `uv build` and published via OIDC Trusted Publisher (`.github/workflows/publish.yml`).
```

#### 10. Обновляем блок установки в `F:\Projects\ScribeWorks\prompt-scribe\README.md`
Найти:
```markdown
## Installation

```bash
pip install prompt-scribe
```
```
Заменить на:
```markdown
## Installation

Recommended (global CLI via `uv`):

```bash
uv tool install prompt-scribe
```

Or via `pip`:

```bash
pip install prompt-scribe
```