"""Minimal Meko Cloud client: MCP (streamable HTTP, JSON-RPC) plus the Datapack REST API.

Standard library only. The API key comes from the MEKO_API_KEY environment variable and is
never logged. Docs: https://docs.mekodata.ai/reference/mcp-server/ and /reference/datapack-api/.
"""
from __future__ import annotations

import base64
import hashlib
import json
import time
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MCP_URL = os.environ.get("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
API_URL = os.environ.get("MEKO_API_URL", "https://api.mekodata.ai/api/v1")
USER_AGENT = "meko-mcp-installer/1.0"  # Meko's WAF rejects requests without a User-Agent
PROTOCOL = "2025-06-18"


class MekoError(RuntimeError):
    pass


def api_key() -> str:
    key = os.environ.get("MEKO_API_KEY", "").strip()
    if not key.startswith("mko_tkn_"):
        raise MekoError("MEKO_API_KEY is not set (expected a key starting with mko_tkn_)")
    return key


def parse_sse(body: str) -> list[dict]:
    """Return the JSON objects carried in an SSE body (or a plain JSON body)."""
    body = body.strip()
    if body.startswith("{"):
        return [json.loads(body)]
    out, buf = [], []
    for line in body.splitlines():
        if line.startswith("data:"):
            buf.append(line[5:].lstrip())
        elif not line.strip() and buf:
            out.append(json.loads("\n".join(buf)))
            buf = []
    if buf:
        out.append(json.loads("\n".join(buf)))
    return out


def tool_payload(result: dict) -> Any:
    """Unwrap an MCP tools/call result into Python data (structured content or JSON text)."""
    if result.get("structuredContent") is not None:
        sc = result["structuredContent"]
        if isinstance(sc, dict) and set(sc) == {"result"}:
            return sc["result"]
        return sc
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    joined = "\n".join(texts)
    try:
        return json.loads(joined)
    except (json.JSONDecodeError, TypeError):
        return joined


def _find_id(data: Any, *keys: str) -> str:
    """Pull an id out of a tool response, whatever the nesting."""
    if isinstance(data, dict):
        for k in keys:
            if isinstance(data.get(k), str):
                return data[k]
        for v in data.values():
            if isinstance(v, (dict, list)):
                try:
                    return _find_id(v, *keys)
                except MekoError:
                    pass
    if isinstance(data, list):
        for v in data:
            try:
                return _find_id(v, *keys)
            except MekoError:
                pass
    raise MekoError(f"no {keys} in response: {str(data)[:200]}")


@dataclass
class Meko:
    agent_id: str = "commonground-harness"
    key: str = field(default_factory=api_key, repr=False)
    session: str | None = field(default=None, repr=False)
    timeout: float = 120.0
    _next_id: int = 0
    _schemas: dict | None = field(default=None, repr=False)
    conversation_id: str | None = None

    # ---- low level -------------------------------------------------------
    def _post(self, payload: dict) -> list[dict]:
        headers = {
            "Authorization": f"Bearer {self.key}",
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL,
        }
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(MCP_URL, data=json.dumps(payload).encode(), headers=headers)
        for attempt in range(4):  # gateway errors (502/503/504) are retried with a short backoff
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    sid = r.headers.get("Mcp-Session-Id")
                    if sid:
                        self.session = sid
                    body = r.read().decode("utf-8", "replace")
                break
            except urllib.error.HTTPError as e:
                if e.code in (502, 503, 504) and attempt < 3:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise MekoError(f"MCP HTTP {e.code}: {e.read()[:300]!r}") from None
        return parse_sse(body) if body.strip() else []

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        if self.session is None and method != "initialize":
            self.initialize()
        self._next_id += 1
        msgs = self._post({"jsonrpc": "2.0", "id": self._next_id, "method": method, "params": params or {}})
        for m in msgs:
            if m.get("id") == self._next_id:
                if "error" in m:
                    raise MekoError(f"{method}: {m['error']}")
                return m.get("result", {})
        raise MekoError(f"{method}: no response")

    def initialize(self) -> dict:
        self.session = None
        self._next_id += 1
        msgs = self._post({"jsonrpc": "2.0", "id": self._next_id, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL, "capabilities": {},
            "clientInfo": {"name": "commonground", "version": "0.1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return msgs[0].get("result", {}) if msgs else {}

    def tools(self) -> list[dict]:
        return self._rpc("tools/list").get("tools", [])

    def schema(self, name: str) -> set[str]:
        """Argument names the server declares for a tool (cached after the first tools/list)."""
        if self._schemas is None:
            self._schemas = {t["name"]: set(t.get("inputSchema", {}).get("properties", {}))
                             for t in self.tools()}
        return self._schemas.get(name, set())

    def call(self, name: str, /, **args: Any) -> Any:
        args = {k: v for k, v in args.items() if v is not None}
        if "agent_id" in self.schema(name):
            args.setdefault("agent_id", self.agent_id)
        if "conversation_id" in self.schema(name) and name != "conversation_create":
            args.setdefault("conversation_id", self.conversation())
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        data = tool_payload(res)
        if res.get("isError") or (isinstance(data, dict) and isinstance(data.get("error"), str)):
            raise MekoError(f"{name}: {str(data)[:400]}")
        return data

    def conversation(self, title: str = "commonground harness", datapack_id: str | None = None,
                     session_id: str | None = None, metadata: dict | None = None) -> str:
        """Conversation that nests this client's calls in Meko traces (created on first use)."""
        if self.conversation_id is None:
            res = self.call("conversation_create", title=title, datapack_id=datapack_id,
                            session_id=session_id or "",
                            metadata=json.dumps(metadata) if metadata else None)
            self.conversation_id = _find_id(res, "conversation_id", "id")
        return self.conversation_id

    # ---- convenience wrappers ---------------------------------------------
    def datapacks(self) -> list[dict]:
        data = self.call("datapack_list")
        if isinstance(data, dict):
            for k in ("datapacks", "items", "data"):
                if isinstance(data.get(k), list):
                    return data[k]
        return data if isinstance(data, list) else []

    def find_datapack(self, name: str) -> dict | None:
        for dp in self.datapacks():
            if name in (dp.get("datapack_name"), dp.get("name")):
                return dp
        return None

    def ensure_datapack(self, name: str, description: str = "") -> str:
        dp = self.find_datapack(name)
        if dp:
            return dp["datapack_id"]
        res = self.rest("POST", "/datapacks", {"name": name, "description": description})
        return res["data"]["datapack_id"]

    def memory_add(self, datapack_id: str, text: str, **kw: Any) -> Any:
        return self.call("memory_add", datapack_id=datapack_id, text=text, **kw)

    def memory_search(self, datapack_id: str, query: str, limit: int = 5) -> list[dict]:
        data = self.call("memory_search", datapack_id=datapack_id, query=query, limit=limit)
        return data.get("results", []) if isinstance(data, dict) else data

    def kb_search(self, datapack_id: str, query: str, limit: int = 5) -> Any:
        return self.call("knowledgebase_search", datapack_id=datapack_id, query=query, limit=limit)

    def upload_document(self, datapack_id: str, path: Path) -> dict:
        raw = path.read_bytes()
        res = self.call("knowledgebase_upload_document", datapack_id=datapack_id, filename=path.name,
                        size=len(raw), content_hash=hashlib.sha256(raw).hexdigest(),
                        content_head_base64=base64.b64encode(raw[:3072]).decode())
        if isinstance(res, dict) and res.get("already_uploaded"):
            return res
        url = res.get("upload_url") or res.get("url")
        if not url:
            raise MekoError(f"upload: no URL in response keys {sorted(res)}")
        method = res.get("method", "PUT").upper()
        fields = res.get("fields")
        if fields:  # presigned POST
            boundary = "----commonground" + hashlib.md5(raw).hexdigest()
            parts = []
            for k, v in fields.items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
                         f"Content-Type: application/octet-stream\r\n\r\n".encode() + raw + b"\r\n")
            parts.append(f"--{boundary}--\r\n".encode())
            body = b"".join(parts)
            req = urllib.request.Request(url, data=body, method="POST",
                                         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        else:
            hdrs = res.get("headers") or {}
            req = urllib.request.Request(url, data=raw, method=method, headers=hdrs)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            r.read()
        return res

    def rest(self, method: str, path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(
            API_URL + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.key}", "User-Agent": USER_AGENT,
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise MekoError(f"REST {method} {path}: HTTP {e.code}: {e.read()[:300]!r}") from None

