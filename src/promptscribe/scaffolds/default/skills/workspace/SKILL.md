---
name: workspace
description: Local conventions and module layout for this prompt-scribe workspace.
---

# Workspace Conventions

- `includes/` — Reusable Markdown modules (with YAML frontmatter `name` and `description`).
- `templates/` — Jinja2 templates for multi-part composition.
- `composed_prompts/` — Generated outputs (add to `.gitignore` if treated as build artifacts).