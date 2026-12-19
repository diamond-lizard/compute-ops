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

_ADDITIONS = (
    # Receipt replacement and abandonment interrupted mid-flight.
    (
        "tests/generic/test_publication_holds.py",
        (
            "test_killed_receipt_replacement_is_held[replacing-switched-prepared-False]",
            "test_killed_receipt_replacement_is_held[replacing-switched-prepared-True]",
            "test_killed_receipt_replacement_is_held[replacing-stable-switched-False]",
            "test_killed_receipt_replacement_is_held[replacing-stable-switched-True]",
            "test_interrupted_abandonment_is_held[never]",
            "test_interrupted_abandonment_is_held[lost]",
        ),
    ),
    # Pin read under another writer or across a real exchange.
    (
        "tests/generic/test_pin_reads.py",
        (
            "test_a_pin_is_read_while_another_process_holds_the_writer",
            "test_a_tree_switched_between_the_inspections_reads_as_changed",
        ),
    ),
    # Busy secondary rejects settlement without releasing current operation.
    (
        "tests/generic/test_operation_handoff.py",
        ("test_busy_secondary_prevents_publication",),
    ),
    # Execution release clears committed consent under the same writer.
    (
        "tests/generic/test_recovery_renewal.py",
        (
            "test_release_revokes_even_a_committed_renewal_under_the_same_writer[target0]",
            "test_release_revokes_even_a_committed_renewal_under_the_same_writer[target1]",
        ),
    ),
    # Pre-swap recovery preserves trusted old key or refuses a third key.
    (
        "tests/generic/test_host_key_resolution.py",
        (
            "test_the_old_key_in_place_cancels_and_removes_only_the_sibling",
            "test_any_other_key_is_refused_and_everything_is_kept",
        ),
    ),
)
EXACT_CASES = tuple(
    f"{module}::{case}" for module, cases in _ADDITIONS for case in cases
)
