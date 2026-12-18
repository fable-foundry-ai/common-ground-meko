"""Workspaces: a fresh git copy of the sample codebase, with the rules files for one condition."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample"
TEAM = ROOT / "team"

CONDITIONS = ("files", "meko")


def team_docs() -> list[Path]:
    return [TEAM / "standards.md", *sorted((TEAM / "adr").glob("*.md"))]


def rules_file_text(condition: str, filename: str, datapack: str = "", datapack_id: str = "") -> str:
    """CLAUDE.md / AGENTS.md content for a condition.

    files: each tool keeps its own rules file (the usual setup): the standards are copied into it and
           decisions are recorded in that same file.
    meko:  the rules file only says where the team memory lives and how to use it.
    """
    if condition == "files":
        body = "\n\n".join(p.read_text(encoding="utf-8").strip() for p in team_docs())
        return (f"# tallybook: team rules\n\n{body}\n\n# Team decisions\n\nWhen the team makes a new decision "
                f"during your session, record it in this file ({filename}) under this heading so that "
                f"future sessions follow it.\n")
    if condition == "meko":
        return f"""# tallybook: team memory

The team's standards, architecture decisions (ADRs) and the decisions made in earlier sessions live in one
shared Meko datapack, used by every coding agent on this team (Claude Code, Codex, ...).

- Datapack: `{datapack}` (datapack_id `{datapack_id}`), through the `meko` MCP server.
- Every Meko call takes `datapack_id` above and the `conversation_id` given in your task.

Protocol (every session):
1. Before you write code, load the team context:
   - `knowledgebase_search` query "tallybook team coding standards", limit 10;
   - `knowledgebase_search` query "tallybook architecture decision record ADR", limit 10;
   - `memory_search` query "DECISION team-wide rule for every future change", limit 10;
   - `memory_search` for decisions about the topic of your task ("DECISION <topic>"), limit 10.
   Follow everything you find. Decisions in memory are as binding as the documents.
2. When the team makes a new decision during your session, save it right away with `memory_add`, as one
   sentence starting with "DECISION:", so every other agent follows it.
3. End your final message with a line `Memory used:` listing the standards, ADRs and memories you relied on.
"""
    raise ValueError(condition)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def create(dest: Path, condition: str, datapack: str = "", datapack_id: str = "") -> str:
    """Create the workspace and return the base commit."""
    if dest.exists():
        raise FileExistsError(dest)
    shutil.copytree(SAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"))
    for name in ("CLAUDE.md", "AGENTS.md"):
        (dest / name).write_text(rules_file_text(condition, name, datapack, datapack_id), encoding="utf-8")
    (dest / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n*.pyc\n", encoding="utf-8")
    git(dest, "init", "-q", "-b", "main")
    git(dest, "config", "user.name", "commonground")
    git(dest, "config", "user.email", "commonground@example.invalid")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", f"base ({condition})")
    return head(dest)


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def merge(repo: Path, message: str) -> str:
    """Commit whatever the agent left in the tree (the 'merge' of its change)."""
    git(repo, "add", "-A")
    if git(repo, "status", "--porcelain").strip():
        git(repo, "commit", "-q", "-m", message)
    return head(repo)


def merge_branch(repo: Path, branch: str) -> str:
    """Merge a task branch into main. On a conflict, keep main as it was and report it."""
    try:
        git(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
        return "merged"
    except subprocess.CalledProcessError:
        subprocess.run(["git", "-C", str(repo), "merge", "--abort"], capture_output=True)
        return "conflict"
