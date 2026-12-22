#!/usr/bin/env python3
# Import compute_ops.maintenance to create, back up and restore a state area.
"""Supported state maintenance, with the types it takes and returns.

``bind_state`` creates a state area for the proven account. ``backup_state``
captures an existing one without contacting a provider. ``restore_state``
installs a backup and assesses it; ``resume_recovery`` reassesses one still
pending. Results of a restoration are in ``compute_ops.api_outcomes`` and its
questions in ``compute_ops.api_interaction``.

The fields of ``Finding`` and ``BackupResult.manifest`` are diagnostic detail
that may change in any 0.x release.
"""

from compute_ops.api_maintenance import resume_recovery
from compute_ops.api_restore import restore_state
from compute_ops.api_storage import DurableStorage, RestoreSource, bind_state
from compute_ops.core.recovery.assess_ports import FindingsPrompter
from compute_ops.core.recovery.assess_prompt import FindingsPrompt
from compute_ops.core.recovery.assess_results import (
    NoRecovery,
    RecoveryComplete,
    RecoveryPending,
    RecoverySuperseded,
    ResumeResult,
    Stop,
)
from compute_ops.core.recovery.assess_types import Code as FindingCode
from compute_ops.core.recovery.assess_types import Finding
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.core.state.backup import BackupResult, backup_state

__all__ = [
    "BackupResult",
    "DurableStorage",
    "Finding",
    "FindingCode",
    "FindingsPrompt",
    "FindingsPrompter",
    "KeygenReader",
    "NoRecovery",
    "RecoveryComplete",
    "RecoveryPending",
    "RecoverySuperseded",
    "RestoreSource",
    "ResumeResult",
    "Stop",
    "backup_state",
    "bind_state",
    "restore_state",
    "resume_recovery",
]
