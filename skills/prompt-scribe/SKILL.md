---
name: prompt-scribe
description: Compose modular LLM system prompts and layered Markdown guidelines from prompts.yml using assembly steps or Jinja2 templates.
---

# Prompt Scribe Agent Protocol

## CLI Interface
- `prompt-scribe init [path] [-s default|example|dev-kit] [-f]` — Scaffold `.prompt_scribe/` directory with `prompts.yml`, `personas/`, `includes/`, `templates/`.
- `prompt-scribe compose [agent_names...] [-c <path/to/prompts.yml>] [-w]` — Build final prompt files into `settings.output_dir` (use `-w` for watch mode).

## Config Schema (`prompts.yml`)
- `settings`: `output_dir`, `templates_dir`, `template` (global fallback), `substitute_in_included_files` (`true`), `warn_on_missing_variables` (`true`).
- `variables`: Global `key: value` map (overridden by `agents.<name>.variables`). Supports `{{ var }}` substitution.
- `agents.<name>`:
  - **Simple Assembly (`assembly:`):** Ordered steps: `include` / `include_raw` (`path`, optional `fit_headings: <1-6>`), `content`, `separator`, `h1`..`h6`.
  - **Jinja2 Mode (`template:`):** Renders Jinja2 template with all resolved variables and `read_file(path, fit_headings=...)` / `read_file_raw(path)` helpers.
  - `output_file`: Optional override relative to `output_dir` (or config dir if path contains `/` or `\`).