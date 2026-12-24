#!/usr/bin/env python3
# Imported by the adoption preview: what keeping changes besides the instance.
"""Kept volumes, cancelled deletions of them and records which give way."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.state.adoption_lookup import Candidate


def kept_lines(found: Candidate, provider: str, command: str) -> list[str]:
    """Name the volumes kept, their cancelled deletions and the replaced records."""
    lines = []
    for volume in found.volumes:
        name = f"{volume.provider}:{volume.native_id}"
        lines += [
            f"  Volume {name} of its rental is kept: it keeps billing and is no",
            f"  longer deleted automatically; `{command} destroy-volume {name}`",
            "  deletes it.",
        ]
    for volume, uncertain in found.cancelled:
        name = f"{volume.provider}:{volume.native_id}"
        lines += [
            f"  An unfinished deletion of volume {name} is cancelled by keeping;",
            f"  `{command} destroy-volume {name}` starts a new one.",
        ]
        if uncertain:
            lines.append("  An earlier request for it may still take effect.")
    lines += [
        f"  The record of instance {provider}:{old}, which has this label and was "
        "recorded as gone, is removed."
        for old in found.replaced
    ]
    return lines
