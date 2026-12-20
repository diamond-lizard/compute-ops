#!/usr/bin/env python3
# Build disposable real backups and prove the verifier never changes them.
"""Fixtures for restore verification: real installations, real backup publication."""

import hashlib
import stat
import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.backup_manifest_codec import (
    decode_manifest,
    encode_manifest,
)
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.restore_verify import verify_backup

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_manifest import BackupManifest

MANIFEST = "manifest.json"


@dataclass(frozen=True, slots=True)
class Fixture:
    """A published backup, its manifest and an empty private scratch parent."""

    backup: Path
    scratch: Path
    manifest: BackupManifest
    slot: str


def _fingerprint(_: Path) -> tuple[str, ...]:
    return ("SHA256:local-test-key",)


def make(tmp_path: Path) -> Fixture:
    """Install, pin one key, back it up and make a 0700 scratch parent."""
    install(tmp_path / "source", pin=b"a local public test key")
    result = backup_state(tmp_path / "source", _fingerprint)
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    return Fixture(result.path, scratch, result.manifest, result.manifest.pins[0].slot)


def tree(path: Path) -> dict[str, tuple[object, ...]]:
    """Record names, types, modes, owners, links, times, inodes and file bytes."""
    seen: dict[str, tuple[object, ...]] = {}
    for item in [path, *sorted(path.rglob("*"))]:
        info = item.lstat()
        data = item.read_bytes() if stat.S_ISREG(info.st_mode) else None
        meta = (info.st_mode, info.st_uid, info.st_nlink, info.st_mtime_ns, info.st_ino)
        seen[str(item.relative_to(path))] = (*meta, data)
    return seen


def refuse(fx: Fixture, error: type[Exception], match: str) -> Exception:
    """Require a refusal that leaves the backup untouched and scratch empty."""
    before = tree(fx.backup)
    with pytest.raises(error, match=match) as caught:
        verify_backup(fx.backup, fx.scratch)
    assert tree(fx.backup) == before
    assert list(fx.scratch.iterdir()) == []
    return caught.value


def rewrite(fx: Fixture, **update: object) -> None:
    """Replace manifest fields in place, keeping the file's inode and mode."""
    manifest = decode_manifest((fx.backup / MANIFEST).read_bytes())
    (fx.backup / MANIFEST).write_bytes(
        encode_manifest(manifest.model_copy(update=update))
    )


def resign(fx: Fixture) -> None:
    """Declare the database file's current size and digest in the manifest."""
    raw = (fx.backup / NAME).read_bytes()
    rewrite(fx, database_size=len(raw), database_digest=hashlib.sha256(raw).hexdigest())


def patch_database(fx: Fixture, offset: int, data: bytes) -> None:
    """Overwrite database bytes, then declare the result in the manifest."""
    with (fx.backup / NAME).open("r+b") as stream:
        stream.seek(offset)
        stream.write(data)
    resign(fx)


def set_header_version(fx: Fixture, version: int) -> None:
    """Change the database's own user_version header field consistently."""
    patch_database(fx, 60, struct.pack(">i", version))
