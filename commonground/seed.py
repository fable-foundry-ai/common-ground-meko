"""Codify the project once: create the team datapack and load standards and ADRs into its knowledge base."""
from __future__ import annotations

import time
from pathlib import Path

from commonground.meko import Meko, MekoError
from commonground.workspace import team_docs


def wait_indexed(m: Meko, datapack_id: str, key: str, timeout: float = 600) -> str:
    t0 = time.time()
    state = "unknown"
    while time.time() - t0 < timeout:
        res = m.call("knowledgebase_document_status", datapack_id=datapack_id, document_key=key)
        state = res.get("state", "unknown") if isinstance(res, dict) else str(res)
        if state in {"completed", "failed", "abandoned", "oversized"}:
            return state
        time.sleep(10)
    return state


def seed(name: str, description: str, docs: list[Path] | None = None, log=print) -> str:
    m = Meko(agent_id="commonground:seed")
    datapack_id = m.ensure_datapack(name, description)
    m.conversation(title=f"seed {name}: team standards and ADRs", datapack_id=datapack_id)
    for path in docs or team_docs():
        res = m.upload_document(datapack_id, path)
        if res.get("already_uploaded"):
            log(f"  {path.name}: already in the knowledge base")
            continue
        state = wait_indexed(m, datapack_id, res["key"])
        log(f"  {path.name}: {state}")
        if state != "completed":
            raise MekoError(f"{path.name} indexing ended as {state}")
    return datapack_id
