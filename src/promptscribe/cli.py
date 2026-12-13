"""
promptscribe.cli
~~~~~~~~~~~~~~~~

This module provides the command-line interface for Prompt Scribe,
powered by Typer. It exposes commands for initializing a project,
composing prompts, and watching for file changes.

@copyright: (c) 2025 by The Scribe Works.
"""
import os
import queue
import time
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Iterator, List

import typer
from inkscribe import ui
from typing_extensions import Annotated
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .composer import PromptComposer, PromptScribeError, _safe_rel

app = typer.Typer(
    name="prompt-scribe",
    help="A powerful, template-based prompt composer for crafting and managing complex instructions for LLMs.",
    add_completion=False,
)

def _set_user_env_var(name: str, value: str) -> bool:
    """Sets a persistent user environment variable on Windows via registry."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment", 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
        return True
    except Exception as e:
        ui.warning(f"Could not persist '{name}' automatically: {e}")
        return False


def _unset_user_env_var(name: str) -> bool:
    """Removes a persistent user environment variable on Windows via registry."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment", 0, winreg.KEY_SET_VALUE) as key:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                ui.info(f"Environment variable '{name}' is not set.")
                return True
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
        return True
    except Exception as e:
        ui.warning(f"Could not remove '{name}' automatically: {e}")
        return False


_WORKSPACE_VARIANTS = (".prompt_scribe", ".prompt-scribe", ".promptscribe")
_SKILL_VARIANTS = ("prompt-scribe", "prompt_scribe", "promptscribe")


def _resolve_workspace_dir(raw_target: Path, default_subdir: str) -> Path:
    resolved = raw_target.expanduser().resolve()
    if resolved.name.lower() in _WORKSPACE_VARIANTS:
        if resolved.exists():
            return resolved
        for candidate in _WORKSPACE_VARIANTS:
            sibling = resolved.parent / candidate
            if sibling.is_dir():
                return sibling
        return resolved

    for candidate in _WORKSPACE_VARIANTS:
        existing = resolved / candidate
        if existing.is_dir():
            return existing
    return resolved / default_subdir


def _resolve_skill_dest(raw_target: Path) -> Path:
    target = raw_target.expanduser().resolve()
    if target.suffix.lower() == ".md":
        return target
    if target.name.lower() in _SKILL_VARIANTS:
        if target.exists():
            return target / "SKILL.md"
        for candidate in _SKILL_VARIANTS:
            sibling = target.parent / candidate
            if sibling.is_dir():
                return sibling / "SKILL.md"
        return target / "SKILL.md"

    for candidate in _SKILL_VARIANTS:
        existing = target / candidate
        if existing.is_dir():
            return existing / "SKILL.md"
    return target / "prompt-scribe" / "SKILL.md"


def _prompt_path_or_cancel(prompt_label: str, default_path: Path) -> Path:
    raw = typer.prompt(f"{prompt_label} (or 'cancel' to abort)", default=str(default_path)).strip()
    if not raw or raw.lower() in {"cancel", "q", "exit"}:
        ui.info("Operation cancelled.")
        raise typer.Exit(code=0)
    return Path(raw).expanduser()


@app.command()
def init(
    path: Annotated[Path | None, typer.Argument(
        help="Target directory (defaults to '.prompt_scribe', or '~/.prompt-scribe' with -g)."
    )] = None,
    global_init: bool = typer.Option(
        False,
        "--global",
        "-g",
        help="Initialize global workspace and set PROMPT_SCRIBE_CONFIG.",
        rich_help_panel="Customization",
    ),
    demo: bool = typer.Option(
        False,
        "--demo",
        "-d",
        help="Include demo scaffold structure (expanded in v0.4.0).",
        rich_help_panel="Customization",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Overwrite existing files if the directory is not empty.",
        rich_help_panel="Customization",
    ),
    unset_env: bool = typer.Option(
        False,
        "--unset",
        "-u",
        help="Remove user environment variable PROMPT_SCRIBE_CONFIG and exit.",
        rich_help_panel="Customization",
    ),
):
    """
    Initializes a clean Prompt Scribe workspace structure.
    """
    if unset_env:
        if _unset_user_env_var("PROMPT_SCRIBE_CONFIG"):
            ui.success("Removed user environment variable 'PROMPT_SCRIBE_CONFIG' (if present).")
        else:
            ui.info("Run 'unset PROMPT_SCRIBE_CONFIG' in your shell profile to remove it.")
        return

    if global_init:
        default_global = Path.home() / ".prompt-scribe"
        target_global = path if path is not None else _prompt_path_or_cancel("Global workspace path", default_global)
        project_path = _resolve_workspace_dir(target_global, ".prompt-scribe")
        project_path.mkdir(parents=True, exist_ok=True)
    else:
        if path is None:
            project_path = Path(".prompt_scribe").resolve()
        else:
            project_path = _resolve_workspace_dir(path, ".prompt_scribe")
        project_path.mkdir(parents=True, exist_ok=True)

    ui.title(f"Initializing Prompt Scribe workspace at '{project_path}'...")

    for d in ("includes", "templates", "composed_prompts"):
        (project_path / d).mkdir(exist_ok=True)

    scaffold_name = "demo" if (demo and (resources.files("promptscribe") / "scaffolds" / "demo").is_dir()) else "default"
    scaffold_path = resources.files("promptscribe") / "scaffolds" / scaffold_name

    def _iter_files(root: Traversable, prefix: Path = Path()) -> Iterator[tuple[Path, Traversable]]:
        for entry in root.iterdir():
            rel = prefix / entry.name
            if entry.is_dir():
                yield from _iter_files(entry, rel)
            elif entry.is_file():
                yield rel, entry

    if scaffold_path.is_dir():
        for rel_path, item in _iter_files(scaffold_path):
            dest_path = project_path / rel_path
            if dest_path.exists() and not force:
                ui.info(f"Skipping existing file: '{_safe_rel(dest_path)}'")
                continue
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(item.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        ui.error(f"Built-in scaffold '{scaffold_name}' not found.")
        raise typer.Exit(code=1)

    ui.success(f"Workspace initialized at '{project_path}'")
    if global_init:
        cfg_file = str(project_path / "prompts.yml")
        if _set_user_env_var("PROMPT_SCRIBE_CONFIG", cfg_file):
            ui.success(f"User environment variable 'PROMPT_SCRIBE_CONFIG' set to '{cfg_file}'")
        else:
            ui.info(f"Set 'PROMPT_SCRIBE_CONFIG={cfg_file}' in your shell profile.")
    ui.info(f"Next steps: customize '{project_path / 'prompts.yml'}' and run 'prompt-scribe compose'")

def _compose_agents(composer: PromptComposer, agent_names: List[str]):
    """Helper function to compose a list of agents."""
    target_agents = agent_names or composer.get_all_agent_names()
    if not target_agents:
        ui.warning("No agents found in configuration. Nothing to compose.")
        return

    for agent_name in target_agents:
        try:
            composer.compose_agent(agent_name)
        except PromptScribeError as e:
            ui.error(f"Error composing agent '{agent_name}': {e}")
            raise typer.Exit(1)


class ChangeHandler(FileSystemEventHandler):
    """Handles file system events and triggers recomposition."""

    def __init__(self, composer: PromptComposer, agent_names: List[str], restart_queue: queue.Queue):
        self.composer = composer
        self.agent_names = agent_names
        self.reverse_dependencies = composer.get_reverse_dependencies()
        self.restart_queue = restart_queue
        
        # Debouncing mechanism
        self.last_event_time = 0
        self.debounce_interval = 0.5  # seconds
    
    def on_any_event(self, event):
        current_time = time.time()
        if (current_time - self.last_event_time) < self.debounce_interval:
            return
        self.last_event_time = current_time

        if event.is_directory or event.event_type not in ['modified', 'created', 'deleted']:
            return
        
        src_path = Path(event.src_path).resolve()
        
        # Ignore events in the output directory
        settings = self.composer.config.get("settings", {})
        output_dir_str = settings.get("output_dir", "composed_prompts")
        output_path = self.composer._resolve_path(output_dir_str)
        if src_path.is_relative_to(output_path):
            return

        ui.info(f"Change detected in '{src_path.relative_to(Path.cwd())}'.")

        try:
            if src_path == self.composer.config_path:
                self.handle_config_change()
            else:
                self.handle_dependency_change(src_path)
        except Exception as e:
            ui.error(f"An error occurred during recomposition: {e}")

    def handle_dependency_change(self, src_path: Path):
        """Handle changes in included files, templates, etc."""
        affected_agents = self.reverse_dependencies.get(src_path)
        if affected_agents:
            ui.info(f"Recomposing affected agents: {', '.join(affected_agents)}")
            # Reload config to catch potential variable changes that affect includes
            fresh_composer = PromptComposer(str(self.composer.config_path))
            _compose_agents(fresh_composer, affected_agents)
        else:
            # If the file is not a direct dependency, just ignore it.
            # This prevents unnecessary recomposition.
            ui.info(f"Change in '{src_path.relative_to(Path.cwd())}' does not affect any known agents. Skipping.")


    def handle_config_change(self):
        """Handle changes in the main prompts.yml file."""
        ui.info("Configuration file changed. Analyzing changes...")

        # 1. Get current watch paths
        old_deps = self.composer.get_all_dependencies()
        old_watch_dirs = {p.parent for p in old_deps}

        # 2. Create a new composer and analyze new dependencies
        fresh_composer = PromptComposer(str(self.composer.config_path))

        with ui.muted():
            fresh_composer.analyze_dependencies()
        
        new_deps = fresh_composer.get_all_dependencies()
        new_watch_dirs = {p.parent for p in new_deps}

        # First, determine what needs to be rebuilt, regardless of whether paths change
        agents_to_rebuild = self.find_changed_agents(self.composer.config, fresh_composer.config)
        
        # Filter out agents that no longer exist in the new configuration.
        existing_agents_in_new_config = set(fresh_composer.get_all_agent_names())
        valid_agents_to_rebuild = agents_to_rebuild & existing_agents_in_new_config

        # Use the filtered list to recompose only valid, existing agents.
        if valid_agents_to_rebuild:
            ui.info(f"Recomposing agents affected by config change: {', '.join(valid_agents_to_rebuild)}")
            _compose_agents(fresh_composer, list(valid_agents_to_rebuild))
        else:
            ui.info("No effective changes detected in agent configurations.")

        # 3. Compare watch paths AND ONLY THEN decide if the watcher needs to be restarted
        if old_watch_dirs != new_watch_dirs:
            ui.info("Watch paths have changed. Signaling for watcher restart.")
            self.restart_queue.put(fresh_composer)
        else:
            # If paths haven't changed, just update the handler's state
            ui.info("Watch paths remain the same.")
            self.composer = fresh_composer
            self.reverse_dependencies = fresh_composer.get_reverse_dependencies()

    def find_changed_agents(self, old_config: dict, new_config: dict) -> set:
        """Compares two config dictionaries to find which agents need rebuilding."""
        agents_to_rebuild = set()
        
        # Global changes trigger a full rebuild of all relevant agents
        if old_config.get('settings') != new_config.get('settings') or \
           old_config.get('variables') != new_config.get('variables'):
            ui.info("Global settings or variables changed. Rebuilding all specified agents.")
            return set(self.agent_names or new_config.get("agents", {}).keys())

        # Agent-specific changes
        old_agents = old_config.get('agents', {})
        new_agents = new_config.get('agents', {})
        all_agent_keys = set(old_agents.keys()) | set(new_agents.keys())
        
        for name in all_agent_keys:
            # If specific agents were requested, only check them
            if self.agent_names and name not in self.agent_names:
                continue
            if old_agents.get(name) != new_agents.get(name):
                agents_to_rebuild.add(name)
        
        return agents_to_rebuild


def _run_watcher(composer: PromptComposer, agent_names: List[str]):
    """Sets up and runs a SINGLE watcher instance.
    Returns a new composer instance if a restart is needed, otherwise None.
    """
    restart_queue: queue.Queue[PromptComposer] = queue.Queue()
    dependencies = composer.get_all_dependencies()
    watch_paths = {p.parent for p in dependencies}

    handler = ChangeHandler(composer, agent_names, restart_queue)
    observer = Observer()
    
    if not watch_paths:
        ui.warning("No dependencies found to watch. Watching only the config file's directory.")
        watch_paths.add(composer.base_dir)

    for path in watch_paths:
        observer.schedule(handler, str(path), recursive=True)
    
    observer.start()
    ui.info(f"Watching for changes in {len(watch_paths)} directories... Press Ctrl+C to stop.")
    try:
        # Block until a restart is signaled
        new_composer = restart_queue.get()
        
        ui.info("Signaled for watcher restart...")
        return new_composer  # Return the new composer to the controlling loop

    except KeyboardInterrupt:
        ui.info("Stopping watcher...")
        return None  # Signal to the controlling loop to exit
    finally:
        if observer.is_alive():
            observer.stop()
            observer.join()
        ui.info("Watcher stopped.")

def _resolve_config_file(config_path: Path | None) -> Path:
    def _expand_dir(p: Path) -> Path:
        resolved = p.expanduser().resolve()
        if resolved.is_dir():
            nested = resolved / ".prompt_scribe" / "prompts.yml"
            return nested if nested.exists() else (resolved / "prompts.yml")
        return resolved

    if config_path is not None:
        return _expand_dir(config_path)

    local_cfg = Path(".prompt_scribe/prompts.yml").resolve()
    if local_cfg.exists():
        return local_cfg

    if env_cfg := os.environ.get("PROMPT_SCRIBE_CONFIG"):
        return _expand_dir(Path(env_cfg))

    global_cfg = (Path.home() / ".prompt-scribe" / "prompts.yml").resolve()
    if global_cfg.exists():
        return global_cfg

    return local_cfg


def _read_builtin_skill() -> str:
    packaged_skill = resources.files("promptscribe") / "SKILL.md"
    if packaged_skill.is_file():
        return packaged_skill.read_text(encoding="utf-8")

    repo_skill = Path(__file__).resolve().parents[2] / "skills" / "prompt-scribe" / "SKILL.md"
    if repo_skill.is_file():
        return repo_skill.read_text(encoding="utf-8")

    ui.error("Built-in SKILL.md not found.")
    raise typer.Exit(code=1)


@app.command()
def skill(
    path: Annotated[Path | None, typer.Argument(
        help="Target file or directory to install SKILL.md (defaults to '~/.agents/skills/prompt-scribe/SKILL.md')."
    )] = None,
    print_only: bool = typer.Option(
        False,
        "--print",
        "-p",
        help="Print SKILL.md to stdout instead of installing.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Overwrite existing SKILL.md if present.",
    ),
):
    """Installs or prints the built-in SKILL.md agent contract."""
    content = _read_builtin_skill()
    if print_only:
        typer.echo(content)
        return

    default_dest = Path.home() / ".agents" / "skills" / "prompt-scribe" / "SKILL.md"
    target = path if path is not None else _prompt_path_or_cancel("Install SKILL.md to", default_dest)
    dest = _resolve_skill_dest(target)

    if dest.exists() and not force:
        ui.warning(f"File '{dest}' already exists. Use -f/--force to overwrite.")
        raise typer.Exit(code=1)

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    ui.success(f"Installed SKILL.md -> '{dest}'")


@app.command()
def compose(
    agent_names: Annotated[List[str] | None, typer.Argument(help="Specific agent(s) to compose. If empty, all agents will be composed.")] = None,
    config_path: Annotated[Path | None, typer.Option("--config", "-c", help="Path to prompts.yml or project directory. Overrides PROMPT_SCRIBE_CONFIG and ./.prompt_scribe/prompts.yml.")] = None,
    watch: bool = typer.Option(False, "--watch", "-w", help="Watch for file changes and recompose automatically."),
):
    """
    Composes final prompt files from templates and includes.
    """
    config_file_path = _resolve_config_file(config_path)
    
    try:
        composer = PromptComposer(str(config_file_path))
    except PromptScribeError as e:
        ui.error(f"Failed to load '{_safe_rel(config_file_path)}': {e}")
        ui.info("Did you forget to run 'prompt-scribe init'? You can also specify a custom config path with --config/-c.")
        raise typer.Exit(code=1)

    _compose_agents(composer, agent_names or [])

    if watch:
        ui.info("Initial dependency analysis for watch mode...")
        with ui.muted():
            composer.analyze_dependencies()

        current_composer = composer
        
        while current_composer:
            current_composer = _run_watcher(current_composer, agent_names or [])
        
        ui.info("Watcher process finished.")