#!/usr/bin/env python3
# Import compute_ops.maintenance to manage state and the machine blacklist.
"""Supported state maintenance, with the types it takes and returns.

``bind_state`` creates a state area for the proven account. ``backup_state``
captures an existing one, and ``migrate_state`` upgrades one, both without
contacting a provider. ``restore_state``
installs a backup and assesses it; ``resume_recovery`` reassesses one still
pending. Results of a restoration are in ``compute_ops.api_outcomes`` and its
questions in ``compute_ops.api_interaction``.

``blacklist_machines``, ``unblacklist_machines`` and ``read_blacklist`` keep the
list of machines in an existing state area, without a session or a provider.
They take a ``MachineIds``, which holds one number or many, as numbers and
ranges. They never create state: the two that change raise
``compute_ops.types.NoRecordsError``, and reading says that there are no
records. ``blacklist_machines_on_new_state`` adds machines with a session and
durable storage instead, and creates the area where there is none. Like
``bind_state``, it asks nothing: the consent is yours. Renting refuses a listed
machine and adds one itself after some failed startups; the search functions do
not apply the list.

The fields of ``Finding`` and ``BackupResult.manifest`` are diagnostic detail
that may change in any 0.x release.
"""

from compute_ops.api_blacklist import blacklist_machines_on_new_state
from compute_ops.api_maintenance import (
    MigrationConfirm,
    migrate_state,
    resume_recovery,
)
from compute_ops.api_restore import restore_state
from compute_ops.api_storage import DurableStorage, RestoreSource, bind_state
from compute_ops.core.blacklist_changes import blacklist_machines, unblacklist_machines
from compute_ops.core.blacklist_listing import BlacklistListing, read_blacklist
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
from compute_ops.core.state.blacklist_types import (
    AddedBy,
    BlacklistEntry,
    Machine,
    ProgramReport,
)
from compute_ops.core.state.blacklist_writes import Addition
from compute_ops.core.state.machine_ids import MachineIds
from compute_ops.core.state.migration import MigrationResult
from compute_ops.core.state.migration_preview import MigrationPreview
from compute_ops.core.state.pin_files import Reader as FingerprintReader

__all__ = [
    "AddedBy",
    "Addition",
    "BackupResult",
    "BlacklistEntry",
    "BlacklistListing",
    "DurableStorage",
    "Finding",
    "FindingCode",
    "FindingsPrompt",
    "FindingsPrompter",
    "FingerprintReader",
    "KeygenReader",
    "Machine",
    "MachineIds",
    "MigrationConfirm",
    "MigrationPreview",
    "MigrationResult",
    "NoRecovery",
    "ProgramReport",
    "RecoveryComplete",
    "RecoveryPending",
    "RecoverySuperseded",
    "RestoreSource",
    "ResumeResult",
    "Stop",
    "backup_state",
    "bind_state",
    "blacklist_machines",
    "blacklist_machines_on_new_state",
    "migrate_state",
    "read_blacklist",
    "restore_state",
    "resume_recovery",
    "unblacklist_machines",
]
