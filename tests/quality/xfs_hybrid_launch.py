"""Build the closed command line for one hybrid worker interpreter."""

import os
import sys
from pathlib import Path

_WORKER = Path(__file__).with_name("xfs_hybrid_worker.py")
_KEEP = frozenset({"PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ"})


def command(root: Path, kind: str, placement: tuple[int, int]) -> list[str]:
    """Start Python with only an allowlisted environment.

    Only an allowlist and the lane's private directories are passed. The
    interpreter ignores PYTHON* variables and the user site directory; the
    environment's own site-packages and .pth files still load.
    """
    kept = [f"{k}={v}" for k, v in os.environ.items() if k in _KEEP or k[:3] == "LC_"]
    private = [
        f"HOME={root / 'home'}",
        f"TMPDIR={root / 'tmp'}",
        f"XDG_CACHE_HOME={root / 'cache'}",
        f"HYPOTHESIS_STORAGE_DIRECTORY={root / 'hypothesis'}",
    ]
    mount, device = map(str, placement)
    python = [sys.executable, "-EsB", str(_WORKER), str(root), kind, mount, device]
    return ["/usr/bin/env", "-i", *kept, *private, *python]
