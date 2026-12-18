from commonground.meko import Meko, _find_id, parse_sse, tool_payload


def test_parse_sse_reads_data_events():
    body = 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'
    assert parse_sse(body) == [{"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}]


def test_parse_sse_accepts_plain_json():
    assert parse_sse('{"id": 2}') == [{"id": 2}]


def test_tool_payload_prefers_structured_content():
    assert tool_payload({"structuredContent": {"result": [1, 2]}, "content": []}) == [1, 2]


def test_tool_payload_decodes_json_text():
    res = {"content": [{"type": "text", "text": '{"results": []}'}]}
    assert tool_payload(res) == {"results": []}


def test_find_id_searches_nested_data():
    assert _find_id({"data": {"conversation_id": "abc"}}, "conversation_id") == "abc"


def test_call_adds_agent_and_conversation_ids_from_schema(monkeypatch):
    m = Meko(key="mko_tkn_test", agent_id="codex:demo")
    m._schemas = {"memory_search": {"query", "agent_id", "conversation_id", "datapack_id"},
                  "datapack_list": {"conversation_id"}}
    m.conversation_id = "conv1"
    sent = {}

    def fake_rpc(method, params=None):
        sent.update(params["arguments"])
        return {"content": [{"type": "text", "text": '{"results": []}'}]}

    monkeypatch.setattr(m, "_rpc", fake_rpc)
    m.call("memory_search", query="x", datapack_id="dp")
    assert sent == {"query": "x", "datapack_id": "dp", "agent_id": "codex:demo", "conversation_id": "conv1"}
    sent.clear()
    m.call("datapack_list")
    assert sent == {"conversation_id": "conv1"}
