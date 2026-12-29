#!/usr/bin/env python3
# Lazy command registration for both compute-ops entry points.
"""Map operator-facing commands to parser targets without importing them."""

COMMANDS = {
    "init-config": (
        "compute_ops.cli.init_config:init_config",
        "Create a new configuration file.",
    ),
    "search": (
        "compute_ops.cli.search:search",
        "Search instance offers or volume offers.",
    ),
    "backup-state": (
        "compute_ops.cli.local_maintenance:backup_state",
        "Create a verified state backup.",
    ),
    "migrate-state": (
        "compute_ops.cli.local_maintenance:migrate_state",
        "Upgrade state; this release has no upgrade to apply.",
    ),
    "setup-check": (
        "compute_ops.cli.setup_check:setup_check",
        "Check configuration, credentials, state directory and provider access.",
    ),
    "status": ("compute_ops.cli.report:status", "Show resources and issues."),
    "reconcile": ("compute_ops.cli.report:reconcile", "Report state discrepancies."),
    "restore-state": (
        "compute_ops.cli.restore:restore_state",
        "Restore a backup or resume recovery.",
    ),
    "rent-instance": (
        "compute_ops.cli.rent:rent_instance",
        "Rent the named instance offer.",
    ),
    "destroy-instance": (
        "compute_ops.cli.resource_action:destroy_instance",
        "Destroy one instance.",
    ),
    "destroy-volume": (
        "compute_ops.cli.resource_action:destroy_volume",
        "Destroy one volume.",
    ),
    "forget": (
        "compute_ops.cli.resource_action_forget:forget",
        "Clear a record after proving absence.",
    ),
    "adopt": (
        "compute_ops.cli.resource_action_records:adopt",
        "Record a live tool-labelled resource.",
    ),
    "record-host-key": (
        "compute_ops.cli.resource_action_records:record_host_key",
        "Pin an independently verified host key.",
    ),
    "blacklist": (
        "compute_ops.cli.blacklist:blacklist",
        "Add, remove or list blacklisted machines.",
    ),
}
