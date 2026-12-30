"""Environment for deterministic local calculation subprocesses."""
from __future__ import annotations

import os


def node_calculation_env() -> dict[str, str]:
    """Keep OS execution settings, but do not pass service credentials to Node."""
    allowed = ("MCP_DATA_ROOT", "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL")
    return {**{key: os.environ[key] for key in allowed if key in os.environ}, "TZ": "Asia/Shanghai"}
