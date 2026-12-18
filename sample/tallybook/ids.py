"""Prefixed, sortable ids: new_id('exp') -> 'exp_000001a3f...'"""
from __future__ import annotations

import itertools
import secrets

_counter = itertools.count(1)


def new_id(prefix: str) -> str:
    return f"{prefix}_{next(_counter):06d}{secrets.token_hex(3)}"
