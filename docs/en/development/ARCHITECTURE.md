# Prompt Scribe: Software Architecture

## 1. Core Philosophy

Prompt Scribe is a declarative tool for composing complex prompts from modular parts. Its architecture is built upon three core principles:

1.  **Separation of Concerns:** The core logic (composition), user interface (CLI), and visual output (UI) are strictly decoupled. This allows for independent testing, maintenance, and evolution of each part.
2.  **Predictability over "Magic":** The final output of a prompt should be clearly and unambiguously derivable from the `prompts.yml` configuration. We avoid implicit behaviors and prefer explicit, declarative steps.
3.  **Configuration as the Primary API:** The `prompts.yml` file is the user's primary interface to the application's logic. All features are designed to be controlled through this file in an intuitive way.

## 2. Key Components (Modules)

The application is divided into three primary modules, each with a single, well-defined responsibility.

*   `promptscribe.cli`: **The Entrypoint.**
    *   **Responsibility:** Handles all command-line interactions, argument parsing (using Typer), and orchestrates the high-level workflow.
    *   **It MUST NOT contain any composition logic.** It only calls the `PromptComposer`.

*   `promptscribe.composer`: **The Engine.**
    *   **Responsibility:** Contains all business logic for loading configuration, resolving variables, and assembling the final prompt strings.
    *   **It MUST NOT produce any direct console output.** All user feedback (info, warnings, errors) is delegated to the `ui` module.

*   `inkscribe`: **External Console Interface.**
    *   **Responsibility:** External dependency providing centralized, theme-based CLI output (`ui.success`, `ui.error`, `ui.muted`, etc.), keeping presentation completely decoupled from `promptscribe`.

## 3. The Composition Lifecycle

This is the central process of the application. The following diagram and steps describe the exact flow for composing a single agent.

```mermaid
graph TD
    A["'compose' command"] --> B["cli.py creates PromptComposer"];
    B --> C{"For each agent"};
    C --> D["composer.py: _resolve_variables()\n(Global + Agent scope)"];
    D --> E{"Is 'assembly' key present?"};
    E -- "Yes" --> F["Run Simple Assembly Mode\n_run_simple_assembly()"];
    E -- "No" --> G["Run Jinja2 Mode"];
    G --> G1{"Find template\n(Agent > Global)"};
    G1 --> G2{"Render template with variables\n(read_file() available)"};
    F --> H["Substitute {{ VAR }} recursively"];
    G2 --> I["Final prompt string is generated"];
    H --> I;
    I --> J["Determine output path\n(Smart logic for output_file)"];
    J --> K["Write to file"];
    K --> C;
```

**Step-by-Step Flow:**

1.  **Initiation:** The `compose` command in `cli.py` instantiates the `PromptComposer`.
2.  **Variable Resolution:** For each agent, the composer first calculates the final variable dictionary by merging global variables with the agent's variables (`_resolve_variables`). Agent-specific variables always override global ones.
3.  **Mode Selection (The Central Fork):** The composer checks for the presence of the `assembly` key in the agent's configuration.
    *   **If `assembly` exists:** The **Simple Assembly Mode** is activated. The `_run_simple_assembly` method iterates through a list of explicit steps (`content`, `include`, etc.), building the prompt sequentially.
    *   **If `assembly` is absent:** The **Jinja2 Mode** is activated by default. The composer finds the appropriate template (agent-specific `template` key overrides the global `settings.template`) and renders it, passing the entire variable dictionary as context.
4.  **Recursive Substitution:** In both modes, any value containing a `{{ VAR }}` placeholder is processed by the `_substitute_variables` function. This function recursively replaces variables with their values, including reading file content for variables that are paths. A depth limit prevents infinite loops.
5.  **Frontmatter Stripping & Heading Normalization:** Non-raw includes (`include` / `read_file`) strip leading YAML frontmatter (`---\n...\n---`) so module metadata stays out of composed prompts. When `fit_headings` is set, ATX headings (`#`) are shifted deterministically line-by-line while ignoring fenced code blocks (` ``` ` / `~~~`).
6.  **Output Path Calculation & File Generation:** Config resolution follows `-c/--config` → `./.prompt_scribe/prompts.yml` → `PROMPT_SCRIBE_CONFIG` → `~/.prompt-scribe/prompts.yml`. The composed prompt string is written to `output_file` (or `<output_dir>/<agent_name>.md`).

## 4. Key Architectural Decisions & Rationale

This section documents the "why" behind critical design choices. Any future development must respect these decisions.

*   **Decision: Dual Composition Modes (`assembly` vs. `template`)**
    *   **Rationale:** To cater to two distinct use cases. **Simple Assembly** provides a straightforward, linear, and "what you see is what you get" experience for common scenarios. **Jinja2 Mode** provides maximum power and flexibility for complex prompts that require loops, conditionals, or advanced text manipulation. Making Jinja2 the default for agents without an `assembly` key simplifies configuration for power users.

*   **Decision: Recursive `{{ VAR }}` Substitution**
    *   **Rationale:** To enable a fully declarative and DRY (Don't Repeat Yourself) configuration. Users can define a value once (like a file path) and reference it anywhere, including within other files. This is the core of the tool's flexibility.

*   **Decision: `read_file()` Function in Jinja2 Environment**
    *   **Rationale:** To make Jinja2 templates self-contained and more powerful. Instead of pre-loading file content in the composer, the template itself can decide which files to read based on its internal logic. This maintains the separation of concerns, keeping presentation logic inside the template.

*   **Decision: Strict Separation of `composer.py` and `inkscribe` UI**
    *   **Rationale:** The composition **engine** must remain decoupled from terminal presentation. Delegating CLI styling to the external `inkscribe` package eliminates duplication and allows testing composition logic independently.

## 5. Guiding Principles for Future Development (The Genome)

1.  **Maintain the Separation of Concerns:** Keep `composer.py` focused on composition logic and delegate all terminal formatting to `inkscribe.ui`. Never add composition logic to `cli.py`.
2.  **Configuration Drives Features:** New features should primarily be exposed through additions to the `prompts.yml` schema. The implementation should be a direct reflection of the configuration.
3.  **Explicit is Better Than Implicit:** When adding new features, prefer clear, explicit configuration keys over behaviors that rely on conventions or "magic".
