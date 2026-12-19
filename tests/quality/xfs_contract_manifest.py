"""On-target contracts to repeat after the complete offline check.

When storage behavior changes, review the corresponding contract and add its
module here if needed. A green run is not full persistent acceptance and does
not establish power-loss durability.
"""

MODULES = (
    # Filesystem qualification and real mount boundaries.
    "tests/generic/test_filesystem_probe.py",
    "tests/generic/test_mount_consumers.py",
    # WAL visibility, recovery and writer exclusion.
    "tests/generic/test_state_transactions.py",
    "tests/generic/test_wal_recovery.py",
    "tests/generic/test_wal_takeover.py",
    "tests/generic/test_wal_exclusion.py",
    # Process death, lock ownership and operation interruption.
    "tests/generic/test_writer_process.py",
    "tests/generic/test_writer_fork.py",
    "tests/generic/test_observation_process.py",
    "tests/generic/test_operation_crashes.py",
    # Publication, rename, recovery and sync failures.
    "tests/generic/test_publication_crashes.py",
    "tests/generic/test_publication_seal.py",
    "tests/generic/test_publication_disposal.py",
    "tests/generic/test_publication_reopen.py",
    "tests/generic/test_protected_traversal.py",
    "tests/generic/test_protected_restart.py",
    "tests/generic/test_filesystem_failures.py",
    # Key replacement and disposal boundaries.
    "tests/generic/test_pin_disposal.py",
    "tests/generic/test_pin_replace_after_swap.py",
    "tests/generic/test_pin_replace_locks.py",
    # Backup capture, restore staging and migration.
    "tests/generic/test_backup_snapshot.py",
    "tests/generic/test_verified_backup.py",
    "tests/generic/test_restore_stage.py",
    "tests/generic/test_installation_isolation.py",
    "tests/generic/test_migration_workflow.py",
    "tests/generic/test_migration_interruption.py",
    "tests/generic/test_backup_directory_failures.py",
    # Native permission denial and retry.
    "tests/generic/test_prepared_classification.py",
    "tests/generic/test_disposal_classification.py",
    # Writer unwind and cross-installation evidence.
    "tests/generic/test_writer_lock.py",
    "tests/generic/test_checked_installation.py",
)
