#!/usr/bin/env python3
# Imported by compute_ops.cli.rent for its --help text.
"""Document the rental's selectors, questions and exit codes."""

RENT_HELP = """Rent exactly the instance quote named as <provider>:<handle>.

This spends money. The quote is checked again and never replaced by another.
--gpu-count, --min-gpu-ram-gb, --disk-gb and --image default to the config keys
of the same name. A volume is attached only with --volume <provider>:<id> or
--create-volume; either needs --mount-path (config key mount_path).
--new-volume-gb (config key new_volume_gb) and --volume-offer apply to
--create-volume only.

The terms are shown before anything is sent. --yes consents to the rental only:
it never acknowledges outstanding charges or chooses to retry an unresolved
create, which are asked at a terminal.

\b
Exit codes: 0 the instance is ready, 1 refused, failed or not ready,
2 invalid usage.
"""
