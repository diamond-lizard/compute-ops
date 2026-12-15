#!/usr/bin/env python3
# Create throwaway unprivileged bind mounts for managed state regression tests.
"""Enter a private user and mount namespace without host effects or privileges."""

import ctypes
import errno
import os
from pathlib import Path
from typing import Final

_NEW_NAMESPACES: Final = 0x10000000 | 0x00020000  # CLONE_NEWUSER | CLONE_NEWNS
_BIND: Final = 0x1000
_PRIVATE_TREE: Final = 0x4000 | 0x40000  # MS_REC | MS_PRIVATE
_ABSENT: Final = frozenset({errno.EPERM, errno.EACCES, errno.ENOSPC, errno.ENOSYS})


class NamespaceUnavailableError(RuntimeError):
    """The host forbids unprivileged namespaces, so this evidence cannot run."""


def _libc() -> ctypes.CDLL:
    return ctypes.CDLL(None, use_errno=True)


def _check(result: int, step: str) -> None:
    """Separate a missing capability from a genuine failure of the fixture."""
    code = ctypes.get_errno()
    if result == 0:
        return
    error = OSError(code, f"{step}: {os.strerror(code)}")
    if code in _ABSENT:
        raise NamespaceUnavailableError(str(error)) from error
    raise error


def _map(name: str, text: str) -> None:
    try:
        Path(f"/proc/self/{name}").write_text(text, encoding="ascii")
    except OSError as error:
        message = f"{name}: {error.strerror}"
        raise NamespaceUnavailableError(message) from error


def enter() -> None:
    """Detach this fresh, single-threaded process from the host's mounts."""
    uid, gid = os.geteuid(), os.getegid()
    libc = _libc()
    _check(libc.unshare(_NEW_NAMESPACES), "unshare")
    _map("setgroups", "deny")
    _map("uid_map", f"{uid} {uid} 1")
    _map("gid_map", f"{gid} {gid} 1")
    _check(libc.mount(None, b"/", None, _PRIVATE_TREE, None), "make private")


def bind(source: Path, target: Path) -> None:
    """Expose a distinct mount that keeps the same device number."""
    result = _libc().mount(os.fsencode(source), os.fsencode(target), None, _BIND, None)
    _check(result, "bind")
