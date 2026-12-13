import pytest
from pathlib import Path
import yaml

@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    """Creates a temporary project structure for testing."""
    prompt_scribe_dir = tmp_path / ".prompt_scribe"
    prompt_scribe_dir.mkdir()

    # --- Create subdirectories ---
    (prompt_scribe_dir / "composed_prompts").mkdir()
    (prompt_scribe_dir / "includes").mkdir()
    (prompt_scribe_dir / "personas").mkdir()
    (prompt_scribe_dir / "templates").mkdir()

    # --- Create sample files ---
    (prompt_scribe_dir / "includes" / "rules.md").write_text("This is a development rule.")
    (prompt_scribe_dir / "personas" / "reviewer.md").write_text("You are a code reviewer.")
    (prompt_scribe_dir / "templates" / "test.jinja2").write_text("Hello, {{ name }}!")

    # --- Create main prompts.yml ---    
    config = {
        "settings": {
            "output_dir": "composed_prompts",
            "templates_dir": "templates",
        },
        "variables": {
            "project_name": "GlobalProject",
            "rules_path": "includes/rules.md",
            "persona_path": "personas/reviewer.md",
        },
        "agents": {
            "simple-assembler-agent": {
                "variables": {
                    "project_name": "AgentSpecificProject",
                },
                "assembly": [
                    {"include": "persona_path"},
                    {"separator": "---"},
                    {"h2": "Rules for {{ project_name }}"},
                    {"include": "rules_path"},
                    {"content": "Final content."}
                ]
            },
            "jinja-agent": {
                "template": "test.jinja2",
                "output_file": "jinja_test.md",
                "variables": {
                    "name": "JinjaTest"
                }
            },
            "no-output-file-agent": {
                "assembly": [
                    {"content": "test"}
                ]
            },
            "circular-var-agent": {
                "variables": {
                    "var1": "{{ var2 }}",
                    "var2": "{{ var1 }}",
                },
                "assembly": [
                    {"content": "{{ var1 }}"}
                ]
            }
        }
    }

    with open(prompt_scribe_dir / "prompts.yml", "w", encoding="utf-8") as f:
        yaml.dump(config, f)

    return tmp_path
