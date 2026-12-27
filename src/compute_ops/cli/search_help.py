#!/usr/bin/env python3
# Imported by compute_ops.cli.search for its --help text.
"""Document both search modes, their filters and their exit codes."""

SEARCH_HELP = """Search one provider for instance quotes or volume offers.

Nothing is rented or reserved, and a later price may differ. --gpu-count,
--min-gpu-ram-gb, --disk-gb and --gpu-model apply to instance search only and
default to the config keys of the same name; the model is optional.
--new-volume-gb (config key new_volume_gb) applies to --volume-offers only.
--volume <provider>:<id> limits instance quotes to that existing volume.

\b
--filter values, with the output field each constrains:
  vast.machine_id=N           vast.machine_id (both modes)
  vast.verified=true|false    vast.verification (instances)
  vast.min_reliability=0..1   vast.reliability (instances)
  vast.region=CODE            vast.location (instances)

vast.verification is verified, deverified, unverified or unknown; unknown
means the offer reported none of the other three. Vast shows a temporarily
deverified host as unverified. A search warns when a returned offer does not
match vast.verified: true expects verified, false expects unverified or
deverified.

\b
Exit codes: 0 success, 1 refused or failed, 2 invalid usage.
"""
