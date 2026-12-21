#!/usr/bin/env python3
# Name one verified backup manifest by content for restore admission.
"""A local content identity of the approved manifest; not live proof or authority."""

from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_manifest_codec import encode_manifest
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.restore_verify import VerifiedBackup

_DOMAIN: Final = b"compute-ops restore snapshot 1\n"


def snapshot_identity(manifest: BackupManifest) -> str:
    """Digest the canonical manifest, which pins every byte and recorded gap."""
    return sha256(_DOMAIN + encode_manifest(manifest)).hexdigest()


@dataclass(frozen=True, slots=True)
class Admission:
    """The content identity a caller approved after verifying one backup.

    It is a local record of what was approved, not a live account proof and not
    a capability: restoring compares it with the manifest actually verified.
    """

    identity: str

    @classmethod
    def of(cls, verified: VerifiedBackup) -> Admission:
        """Admit exactly the manifest that verification returned."""
        return cls(snapshot_identity(verified.manifest))


def require_admitted(
    admission: Admission, manifest: BackupManifest, snapshot_id: str
) -> str:
    """Return the verified manifest's identity if it is the admitted one.

    The restoration receipt must carry that same identity.
    """
    identity = snapshot_identity(manifest)
    if admission.identity != identity or snapshot_id != identity:
        message = "Backup differs from the admitted snapshot identity"
        raise SnapshotMismatchError(message)
    return identity
