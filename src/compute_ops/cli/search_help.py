#!/usr/bin/env python3
# Imported by compute_ops.cli.search for its --help text.
"""Document both search modes, their filters and their exit codes."""

SEARCH_HELP = """Search one provider for instance offers or volume offers.

Nothing is rented or reserved, and a later price may differ. --gpu-count,
--min-gpu-ram-gb, --disk-gb and --gpu-model apply to instance search only and
default to the config keys of the same name; the model is optional.
--new-volume-gb (config key new_volume_gb) applies to --volume-offers only.
--volume <provider>:<id> limits instance offers to that existing volume.

Offers on blacklisted machines are left out, and the last line says how many.
--show-blacklisted lists them too, with the reason in a Blacklisted column. The
list is read from state_dir; with no records there yet, it is empty. If it
cannot be read, every offer is shown without that column, a warning goes to
standard error and the exit code stays 0. The limit of 100 offers applies
before any is left out.
rent-instance still refuses a listed machine shown here, and refuses every
rental while the list cannot be read.

\b
--filter values, with the output field each constrains:
  vast.machine_id=N           vast.machine_id (both modes)
  vast.verified=true|false    vast.verification (instances)
  vast.min_reliability=0..1   vast.reliability (instances)
  vast.region=CODE            vast.location (instances)

vast.verification is verified, deverified, unverified or unknown; unknown
means the offer reported none of the other three. Vast shows a temporarily
deverified host as unverified. A search warns when a listed offer does not
match vast.verified: true expects verified, false expects unverified or
deverified. Hidden offers are neither counted nor shown.

\b
Exit codes: 0 success, 1 refused or failed, 2 invalid usage.
"""
