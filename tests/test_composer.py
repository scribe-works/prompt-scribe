from pathlib import Path

from promptscribe.composer import PromptComposer


def test_simple_assembly_and_variable_override(project_dir: Path):
    config_path = project_dir / ".prompt_scribe" / "prompts.yml"
    composer = PromptComposer(str(config_path))
    composer.compose_agent("simple-assembler-agent")

    out_file = project_dir / ".prompt_scribe" / "composed_prompts" / "simple-assembler-agent.md"
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")

    assert "You are a code reviewer." in content
    assert "## Rules for AgentSpecificProject" in content
    assert "This is a development rule." in content
    assert "Final content." in content


def test_jinja_mode_with_output_file(project_dir: Path):
    config_path = project_dir / ".prompt_scribe" / "prompts.yml"
    composer = PromptComposer(str(config_path))
    composer.compose_agent("jinja-agent")

    out_file = project_dir / ".prompt_scribe" / "composed_prompts" / "jinja_test.md"
    assert out_file.exists()
    assert out_file.read_text(encoding="utf-8") == "Hello, JinjaTest!"


def test_fit_headings_ignores_fenced_code_blocks(project_dir: Path):
    config_path = project_dir / ".prompt_scribe" / "prompts.yml"
    composer = PromptComposer(str(config_path))

    sample = (
        "# Main Title\n\n"
        "Text with - list item\n\n"
        "```python\n"
        "# python comment should stay level 1\n"
        "x = 1\n"
        "```\n\n"
        "## Subsection\n"
    )
    shifted = composer._process_markdown_content(sample, fit_level=3)

    assert "### Main Title\n" in shifted
    assert "#### Subsection\n" in shifted
    assert "# python comment should stay level 1\n" in shifted
    assert "Text with - list item\n" in shifted


def test_circular_variables_do_not_crash(project_dir: Path):
    config_path = project_dir / ".prompt_scribe" / "prompts.yml"
    composer = PromptComposer(str(config_path))
    composer.compose_agent("circular-var-agent")

    out_file = project_dir / ".prompt_scribe" / "composed_prompts" / "circular-var-agent.md"
    assert out_file.exists()