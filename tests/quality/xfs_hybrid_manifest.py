"""Reviewed XFS selectors: the contract baseline plus additional modules and cases.

The XFS diagnostic repeats these on XFS after the complete offline run on tmpfs.
Whole modules replace any baseline exact case they cover. A green run is
diagnostic only and not storage acceptance.
"""

from xfs_contract_manifest import EXACT_CASES, MODULES
from xfs_contract_selection import contract_selectors

# Module stems below tests/generic, each as test_<stem>.py.
_ADDED_MODULES = """
abandonment_barrier backup_destination_default backup_directory
backup_snapshot_failures backup_snapshot_refusals checked_changes
filesystem_probe_cleanup filesystem_sync history_recovery input_access_restart
installation_grants installation_guard installation_paths installation_wal
migration_atomic migration_atomic_rollback migration_report migration_source_copy
migration_source_refusals operation_handoff operation_recovery pin_bootstrap_sync
pin_replace_files pin_replace_files_leftovers pin_replace_files_refusals
protected_access publication_barrier publication_boundaries publication_interrupts
publication_receipt publication_restart publication_sql reader_isolation
recovery_execution recovery_renewal rental_crashes restore_stage_agreement
restore_stage_exit restore_stage_failures restore_stage_locking
restore_stage_private restore_stage_replacement restore_stage_revalidation
restore_verify_refusals restore_verify_workspace settlement_lock traversal_preflight
wal_access wal_scope
"""

# Lines of "stem function [variant ...]"; a bare function selects all its variants.
# A trailing backslash continues a line that would be too long.
_ADDED_CASES = """
backup_destination_route test_existing_final_entry_is_refused dangling directory file
backup_destination_route \
test_only_the_private_backups_directory_holds_explicit_destinations
backup_destination_route test_other_writable_parent_needs_sticky_ownership
host_key_resolution test_the_new_key_in_place_is_recorded_as_trusted
layout_damage test_conflicting_witness_and_linked_marker_are_rejected
layout_identity test_foreign_database_refused_even_with_its_own_stamp
layout_identity test_no_bare_or_aliased_live_reads
layout_identity test_reidentification_requires_private_stage
migration_source test_admitted_schema_backs_up_after_a_matching_preview
native_rename test_real_directory_operations_follow_the_pinned_parent
operation_lifetime test_unresolved_release_and_resume_share_the_same_inode
operation_observations test_retired_work_never_inherits_a_live_lock
operation_observations test_shared_readers_and_unrelated_writer_are_not_execution
operation_retirement test_only_an_idle_object_of_a_recorded_job_is_removed
pin_bootstrap_resume test_a_crash_after_the_intent_and_before_the_file_resumes
pin_bootstrap_resume test_a_crash_between_recording_ssh_and_settling_the_pin_resumes
pin_files test_absent_and_empty_files_mean_no_key_yet
pin_files test_file_changed_by_the_reader_is_refused
pin_files test_group_readable_file_is_refused_before_reading
report_readonly test_reports_leave_records_revisions_and_managed_files_unchanged
report_readonly test_status_renders_while_another_process_holds_the_writer
restore_verify test_verified_backup_leaves_source_and_scratch_untouched
restore_verify_limits test_workspace_that_cannot_be_opened_leaves_nothing_behind
sqlite_open test_busy_wal_open_fails_closed_then_recovers
stage_grants test_only_this_writers_reservation_is_granted
stage_grants test_substituted_stage_is_refused
writer_paths test_read_existing_does_not_prepare_missing_state
writer_paths test_root_swap_invalidates_borrowed_owner
writer_paths test_unsafe_lock_entries_are_not_repaired \
directory fifo hardlink public symlink
"""


def _modules(stems: str) -> tuple[str, ...]:
    return tuple(f"tests/generic/test_{stem}.py" for stem in stems.split())


def _cases(lines: str) -> tuple[str, ...]:
    cases: list[str] = []
    for line in lines.split("\n"):
        if not line:
            continue
        stem, function, *variants = line.split()
        base = f"tests/generic/test_{stem}.py::{function}"
        cases.extend(f"{base}[{variant}]" for variant in variants)
        if not variants:
            cases.append(base)
    return tuple(cases)


def selectors() -> tuple[str, ...]:
    """Combine baseline and additions; a whole module replaces covered cases."""
    modules = (*MODULES, *_modules(_ADDED_MODULES))
    whole = set(modules)
    exact = tuple(
        case
        for case in (*EXACT_CASES, *_cases(_ADDED_CASES))
        if case.partition("::")[0] not in whole
    )
    return contract_selectors(modules, exact)
