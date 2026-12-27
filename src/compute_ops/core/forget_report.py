#!/usr/bin/env python3
# Imported by forgetting: word what an instance's saved records say.
"""Every ID and label is listed; no record is said to be the right one."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.state.instance_found import Records
    from compute_ops.core.state.instance_records import Row

INTERRUPTED = " (its removal was interrupted)"
HOST_KEY = "host-key record of "


def _record(provider: str, row: Row) -> list[str]:
    """Name the three records of one instance record."""
    found = [f"instance record {row.provider}:{row.native_id} (label {row.label})"]
    if row.key_id is None:
        found.append("host-key record missing")
    else:
        found.append(f"host-key record {row.key_provider}:{row.key_id}")
    if row.attempt_id is not None:
        made = "rental attempt missing"
        if row.made_by is not None:
            ref = "no ID" if row.made_id is None else f"{provider}:{row.made_id}"
            made = f"rental attempt {ref} (label {row.made_label})"
        found.append(made)
    return found


def removed(records: Records) -> list[str]:
    """Return one line for each record which discarding removes."""
    lines = []
    if records.target is not None:
        row = records.target
        lines.append(
            f"instance record {row.provider}:{row.native_id} (label {row.label})"
        )
    for key in records.keys:
        name = f"{HOST_KEY}{records.provider}:{key.instance_id}"
        if key.state == "removing":
            name += INTERRUPTED
        lines.append(name)
    return lines


def labels(records: Records) -> frozenset[str]:
    """Return the labels the target's record and attempt carry."""
    row = records.target
    if row is None:
        return frozenset()
    return frozenset(x for x in (row.label, row.made_label) if x is not None)


def contradiction(records: Records) -> str:
    """Say how the records disagree and what to check, without choosing one."""
    name = f"{records.provider}:{records.named}"
    if records.target is None:
        keys = ", ".join(f"{records.provider}:{k.instance_id}" for k in records.keys)
        return (
            f"The saved records of instance {name} do not fit together: the host-key "
            f"record of {keys} has no instance record. Check the Vast console for "
            f"{keys}"
        )
    found = ", ".join(_record(records.provider, records.target))
    text = (
        f"The saved records of instance {name} do not fit together: {found}. "
        "compute-ops does not know which of them is right"
    )
    if records.others:
        mixed = "; ".join(
            ", ".join(_record(records.provider, row)) for row in records.others
        )
        text += f". Another instance's records are mixed in: {mixed}"
    ids = ", ".join(f"{records.provider}:{i}" for i in sorted(records.ids))
    return f"{text}. Check the Vast console for {ids} and for each label shown"
