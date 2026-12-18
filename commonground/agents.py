"""Run Claude Code and Codex headless on a workspace, with or without the shared Meko datapack.

Nothing is written to the user's global agent configuration: Meko is attached per run (Claude Code:
--mcp-config with the key taken from the environment; Codex: -c mcp_servers.meko.* overrides with
bearer_token_env_var). The API key itself never appears on a command line or in a file.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from commonground.meko import MCP_URL, USER_AGENT

CLAUDE_MODEL = os.environ.get("CG_CLAUDE_MODEL", "sonnet")
CODEX_MODEL = os.environ.get("CG_CODEX_MODEL", "gpt-6.1-sol")
CODEX_EFFORT = os.environ.get("CG_CODEX_EFFORT", "medium")
TIMEOUT = int(os.environ.get("CG_AGENT_TIMEOUT", "900"))

CLAUDE_TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(python -m pytest*)", "Bash(python *)", "Bash(python3 *)", "Bash(pytest*)",
                "Bash(ls*)", "Bash(cat *)", "Bash(git diff*)", "Bash(git status*)"]


@dataclass
class MekoCall:
    tool: str
    args: dict
    result: Any
    error: str | None = None


@dataclass
class RunRecord:
    agent: str
    model: str
    returncode: int
    seconds: float
    final: str
    meko_calls: list[MekoCall] = field(default_factory=list)
    shell_commands: int = 0
    tokens: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _parse_text_json(text: Any) -> Any:
    if isinstance(text, list):
        text = "\n".join(c.get("text", "") for c in text if isinstance(c, dict))
    if isinstance(text, str):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    return text


def parse_claude_stream(lines: list[str]) -> tuple[list[MekoCall], int, str, dict]:
    pending: dict[str, MekoCall] = {}
    calls: list[MekoCall] = []
    shell, final, usage = 0, "", {}
    for raw in lines:
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    name = block.get("name", "")
                    if name.startswith("mcp__meko__"):
                        call = MekoCall(name.removeprefix("mcp__meko__"), block.get("input", {}), None)
                        pending[block["id"]] = call
                        calls.append(call)
                    elif name == "Bash":
                        shell += 1
        elif ev.get("type") == "user":
            for block in ev.get("message", {}).get("content", []) if isinstance(ev.get("message", {}).get("content"), list) else []:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                    call = pending.pop(block["tool_use_id"])
                    call.result = _parse_text_json(block.get("content"))
                    if block.get("is_error"):
                        call.error = str(call.result)[:300]
        elif ev.get("type") == "result":
            final = ev.get("result", "") or ""
            u = ev.get("usage", {}) or {}
            usage = {"input": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                     + u.get("cache_creation_input_tokens", 0),
                     "output": u.get("output_tokens", 0), "turns": ev.get("num_turns"),
                     "cost_usd_list_price": ev.get("total_cost_usd")}
    return calls, shell, final, usage


def parse_codex_jsonl(lines: list[str]) -> tuple[list[MekoCall], int, str, dict]:
    calls: list[MekoCall] = []
    shell, final = 0, ""
    usage = {"input": 0, "output": 0, "turns": 0}
    for raw in lines:
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        item = ev.get("item", {})
        if ev.get("type") == "item.completed":
            if item.get("type") == "mcp_tool_call" and item.get("server") == "meko":
                res = item.get("result") or {}
                calls.append(MekoCall(item.get("tool", ""), item.get("arguments") or {},
                                      _parse_text_json(res.get("content")) if res else None,
                                      (item.get("error") or {}).get("message") if isinstance(item.get("error"), dict)
                                      else item.get("error")))
            elif item.get("type") == "command_execution":
                shell += 1
            elif item.get("type") == "agent_message":
                final = item.get("text", "")
        elif ev.get("type") == "turn.completed":
            u = ev.get("usage", {})
            usage["input"] += u.get("input_tokens", 0)
            usage["output"] += u.get("output_tokens", 0) + u.get("reasoning_output_tokens", 0)
            usage["turns"] += 1
    return calls, shell, final, usage


def claude_md_excludes(workspace: Path) -> list[str]:
    """CLAUDE.md files outside the workspace (parents and user level) that must not leak into the run."""
    out = [str(Path.home() / ".claude" / "CLAUDE.md")]
    for parent in workspace.resolve().parents:
        for name in ("CLAUDE.md", "CLAUDE.local.md"):
            if (parent / name).exists():
                out.append(str(parent / name))
    return out


def claude_command(workspace: Path, prompt: str, meko: bool, mcp_config: Path) -> list[str]:
    cmd = ["claude", "-p", "--model", CLAUDE_MODEL, "--no-session-persistence", "--strict-mcp-config",
           "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
           "--settings", json.dumps({"claudeMdExcludes": claude_md_excludes(workspace)}),
           "--disallowedTools", "WebFetch", "WebSearch", "Task",
           "--allowedTools", *CLAUDE_TOOLS, *(["mcp__meko"] if meko else [])]
    if meko:
        cmd += ["--mcp-config", str(mcp_config)]
    return cmd + ["--", prompt]


def codex_command(workspace: Path, prompt: str, meko: bool) -> list[str]:
    cmd = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "-m", CODEX_MODEL,
           "-c", f'model_reasoning_effort="{CODEX_EFFORT}"', "-s", "workspace-write", "-C", str(workspace)]
    if meko:
        cmd += ["-c", f'mcp_servers.meko.url="{MCP_URL}"',
                "-c", 'mcp_servers.meko.bearer_token_env_var="MEKO_API_KEY"',
                "-c", f'mcp_servers.meko.http_headers={{"User-Agent"="{USER_AGENT}"}}',
                # without this, `codex exec` (approval policy "never") rejects Meko write tools such as memory_add
                "-c", 'mcp_servers.meko.default_tools_approval_mode="approve"']
    return cmd + [prompt]


def write_mcp_config(path: Path) -> Path:
    """Claude Code expands ${MEKO_API_KEY} from the environment: the key is never stored in the file."""
    path.write_text(json.dumps({"mcpServers": {"meko": {
        "type": "http", "url": MCP_URL,
        "headers": {"Authorization": "Bearer ${MEKO_API_KEY}", "User-Agent": USER_AGENT}}}}), encoding="utf-8")
    return path


def run_agent(agent: str, workspace: Path, prompt: str, meko: bool, log_path: Path,
              env_extra: dict | None = None) -> RunRecord:
    env = dict(os.environ, **(env_extra or {}))
    if not meko:
        env.pop("MEKO_API_KEY", None)
    if agent == "claude":
        cmd = claude_command(workspace, prompt, meko, write_mcp_config(log_path.with_suffix(".mcp.json")))
        model = CLAUDE_MODEL
    elif agent == "codex":
        cmd = codex_command(workspace, prompt, meko)
        model = f"{CODEX_MODEL} ({CODEX_EFFORT})"
    else:
        raise ValueError(agent)
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8") as log, \
            open(log_path.with_suffix(".stderr.txt"), "w", encoding="utf-8") as err:
        try:
            proc = subprocess.run(cmd, cwd=workspace, env=env, stdout=log, stderr=err,
                                  text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = -9
    seconds = round(time.time() - t0, 1)
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    parse = parse_claude_stream if agent == "claude" else parse_codex_jsonl
    calls, shell, final, usage = parse(lines)
    return RunRecord(agent, model, rc, seconds, final, calls, shell, usage)
