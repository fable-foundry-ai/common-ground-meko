import json

from commonground import agents, trace, workspace
from commonground.agents import MekoCall


def test_parse_codex_jsonl_extracts_meko_calls_and_usage():
    lines = [
        json.dumps({"type": "item.completed", "item": {"type": "mcp_tool_call", "server": "meko", "tool": "memory_search",
                    "arguments": {"query": "q"}, "result": {"content": [{"type": "text", "text": '{"results": []}'}]}}}),
        json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "ls"}}),
        json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "done"}}),
        json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2, "reasoning_output_tokens": 1}}),
    ]
    calls, shell, final, usage = agents.parse_codex_jsonl(lines)
    assert [c.tool for c in calls] == ["memory_search"] and calls[0].result == {"results": []}
    assert (shell, final, usage["input"], usage["output"]) == (1, "done", 10, 3)


def test_parse_claude_stream_pairs_tool_use_and_result():
    lines = [
        json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "mcp__meko__memory_add", "input": {"text": "DECISION: x"}},
            {"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "ls"}}]}}),
        json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": '{"results": [{"id": "m1", "memory": "DECISION: x"}]}'}]}]}}),
        json.dumps({"type": "result", "result": "ok", "num_turns": 3, "usage": {"input_tokens": 5, "output_tokens": 7}}),
    ]
    calls, shell, final, usage = agents.parse_claude_stream(lines)
    assert calls[0].tool == "memory_add" and calls[0].result["results"][0]["id"] == "m1"
    assert (shell, final, usage["output"]) == (1, "ok", 7)


def test_summarize_and_decision_evidence():
    calls = [
        MekoCall("knowledgebase_search", {}, {"results": [{"id": "k1", "chunk_text": "Section: standards > [S2] Domain errors only"}]}),
        MekoCall("memory_search", {}, {"results": [{"id": "m1", "memory": "DECISION: rates are basis points, names end with _bps",
                                                    "agent_id": "claude_code:tallybook", "score": 0.4}]}),
        MekoCall("context_search", {}, {"results": {"memory": [], "knowledge_base": [
            {"id": "k2", "chunk_text": "Section: ADR-003: Public functions take keyword-only arguments"}]}}),
    ]
    s = trace.summarize(calls)
    assert s["knowledge_read"] == ["ADR-003", "S2"]
    ev = trace.decision_evidence("D2", s)
    assert ev["read"][0]["writer"] == "claude_code:tallybook"
    assert trace.decision_evidence("D1", s)["read"] == []


def test_commands_never_contain_the_key(tmp_path, monkeypatch):
    monkeypatch.setenv("MEKO_API_KEY", "mko_tkn_secret")
    cfg = agents.write_mcp_config(tmp_path / "m.json")
    assert "mko_tkn_secret" not in cfg.read_text()
    for cmd in (agents.claude_command(tmp_path, "p", True, cfg), agents.codex_command(tmp_path, "p", True)):
        assert not any("mko_tkn_secret" in part for part in cmd)


def test_rules_files_differ_by_condition():
    files = workspace.rules_file_text("files", "AGENTS.md")
    meko = workspace.rules_file_text("meko", "AGENTS.md", "pack", "id-1")
    assert "[S1] Money is integer cents" in files and "AGENTS.md" in files
    assert "[S1]" not in meko and "id-1" in meko and "memory_add" in meko


def test_codex_command_approves_meko_tools_and_isolates_config(tmp_path):
    cmd = agents.codex_command(tmp_path, "p", True)
    assert 'mcp_servers.meko.default_tools_approval_mode="approve"' in cmd
    assert "--ignore-user-config" in cmd and "--ephemeral" in cmd
    assert not any("mcp_servers" in c for c in agents.codex_command(tmp_path, "p", False))


def test_report_summary_counts_followed_and_conflicts(tmp_path):
    import json
    from commonground import report

    def row(task, kind, status, merged="merged"):
        return {"scenario": "review-lag", "condition": "meko", "order": "claude-first", "task": task, "kind": kind,
                "agent": "codex", "decision": "D1", "decision_check": {"status": status, "evidence": ""},
                "findings": [], "tests": {"passed": True}, "seconds": 60, "tokens": {"input": 1000, "output": 10},
                "meko_tools": [], "decision_evidence": {"read": []}, "merged": merged}
    run = tmp_path / "r1-lag-meko-claude-first"
    run.mkdir()
    (run / "results.json").write_text(json.dumps([row("T1", "teach", "followed"),
                                                  row("T2", "apply", "followed", "conflict"),
                                                  row("T4", "apply", "violated")]))
    text = report.summary([run])
    assert "**1/2 (50%)**" in text and "| 1 | 1.0 |" in text
