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


def test_strip_frontmatter_in_include_vs_include_raw(project_dir: Path, tmp_path: Path, monkeypatch):
    from typer.testing import CliRunner
    from promptscribe.cli import app

    includes_dir = project_dir / ".prompt_scribe" / "includes"
    module_file = includes_dir / "mod.md"
    module_file.write_text(
        "---\nname: sample\ndescription: demo module\n---\n\n# Module Title\n\nBody text\n---\nFooter",
        encoding="utf-8",
    )

    config_path = project_dir / ".prompt_scribe" / "prompts.yml"
    composer = PromptComposer(str(config_path))

    stripped = composer._get_and_process_file_content("includes/mod.md", "simple-assembler-agent", strip_frontmatter=True)
    raw = composer._get_and_process_file_content("includes/mod.md", "simple-assembler-agent", strip_frontmatter=False)

    assert "name: sample" not in stripped
    assert stripped.startswith("# Module Title")
    assert "---\nFooter" in stripped
    assert raw.startswith("---\nname: sample")

    runner = CliRunner()
    skill_res = runner.invoke(app, ["skill", "-p"])
    assert skill_res.exit_code == 0
    assert "name: prompt-scribe" in skill_res.stdout

    skill_out = project_dir / "custom_skills"
    install_res = runner.invoke(app, ["skill", str(skill_out)])
    assert install_res.exit_code == 0
    assert (skill_out / "prompt-scribe" / "SKILL.md").exists()

    for folder_name in ("prompt-scribe", "prompt_scribe", "promptscribe"):
        skill_out_exact = project_dir / f"exact_{folder_name}" / folder_name
        install_exact_res = runner.invoke(app, ["skill", str(skill_out_exact)])
        assert install_exact_res.exit_code == 0
        assert (skill_out_exact / "SKILL.md").exists()

    clean_cwd = tmp_path / "clean_cwd"
    clean_cwd.mkdir()
    monkeypatch.chdir(clean_cwd)

    compose_res = runner.invoke(app, ["compose", "jinja-agent"], env={"PROMPT_SCRIBE_CONFIG": str(config_path)})
    assert compose_res.exit_code == 0


def test_resolve_workspace_and_skill_variants(tmp_path: Path):
    from promptscribe.cli import _resolve_skill_dest, _resolve_workspace_dir

    # Workspace: existing .prompt_scribe prevents creating sibling .promptscribe or .prompt-scribe
    repo = tmp_path / "repo"
    existing_ws = repo / ".prompt_scribe"
    existing_ws.mkdir(parents=True)

    assert _resolve_workspace_dir(repo, ".prompt-scribe") == existing_ws.resolve()
    assert _resolve_workspace_dir(repo / ".promptscribe", ".prompt-scribe") == existing_ws.resolve()
    assert _resolve_workspace_dir(repo / ".prompt-scribe", ".prompt-scribe") == existing_ws.resolve()

    # Clean repo creates default subdir; repo named 'prompt-scribe' does not get confused with '.prompt-scribe'
    clean_repo = tmp_path / "prompt-scribe"
    clean_repo.mkdir()
    assert _resolve_workspace_dir(clean_repo, ".prompt_scribe") == (clean_repo / ".prompt_scribe").resolve()

    # Skill: existing prompt_scribe inside skills dir prevents creating sibling prompt-scribe
    skills_dir = tmp_path / "skills"
    existing_skill = skills_dir / "prompt_scribe"
    existing_skill.mkdir(parents=True)

    assert _resolve_skill_dest(skills_dir) == (existing_skill / "SKILL.md").resolve()
    assert _resolve_skill_dest(skills_dir / "prompt-scribe") == (existing_skill / "SKILL.md").resolve()
    assert _resolve_skill_dest(tmp_path / "custom.md") == (tmp_path / "custom.md").resolve()