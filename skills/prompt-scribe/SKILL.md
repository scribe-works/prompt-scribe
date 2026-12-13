---
name: prompt-scribe
description: Compose modular LLM system prompts and layered Markdown guidelines from prompts.yml using assembly steps or Jinja2 templates.
---

# Prompt Scribe Agent Protocol

If the target config repository contains a local `SKILL.md` or `AGENTS.md`, follow its directory conventions.

## CLI Interface
- `prompt-scribe skill [path] [-p|--print] [-f|--force]` — Install `SKILL.md` into `<path>/prompt-scribe/SKILL.md` (default `~/.agents/skills/prompt-scribe/SKILL.md`, prompts if `path` omitted) or print to stdout with `-p`.
- `prompt-scribe init [path] [-g|--global] [-d|--demo] [-f|--force] [-u|--unset]` — Initialize clean workspace in `.prompt_scribe/` (silent) or globally in `<path>/.prompt-scribe` (interactive prompt if `path` omitted, default `~/.prompt-scribe`; sets `PROMPT_SCRIBE_CONFIG`). Use `-u` to remove `PROMPT_SCRIBE_CONFIG`.
- `prompt-scribe compose [agent_names...] [-c|--config <path>] [-w|--watch]` — Build final prompt files. Config resolution: `-c` → `./.prompt_scribe/prompts.yml` → `PROMPT_SCRIBE_CONFIG` → `~/.prompt-scribe/prompts.yml`.

## Config Schema (`prompts.yml`)
- `settings`: `output_dir`, `templates_dir`, `template` (global fallback), `substitute_in_included_files` (`true`), `warn_on_missing_variables` (`true`).
- `variables`: Global `key: value` map (overridden by `agents.<name>.variables`). Supports `{{ var }}` substitution.
- `agents.<name>`:
  - **Simple Assembly (`assembly:`):** Ordered steps: `include` / `include_raw` (`path`, optional `fit_headings: <1-6>`), `content`, `separator`, `h1`..`h6`.
  - **Jinja2 Mode (`template:`):** Renders Jinja2 template with all resolved variables and `read_file(path, fit_headings=...)` / `read_file_raw(path)` helpers.
  - `output_file`: Optional override relative to `output_dir` (or config dir if path contains `/` or `\`).