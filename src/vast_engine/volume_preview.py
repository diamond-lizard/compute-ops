"""What deleting one volume means, read from whoever records it.

A volume's cached contents --- the Python environment and the model
weights --- are the point of the volume, and go with it when it is
deleted. What a workflow's own records describe is what can be said;
a volume no workflow claims is described honestly as unknown rather
than invented.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.destroy_preview import UNCLAIMED, DestructionPreview
from vast_engine.record_store import list_records
from vast_engine.state_records import VolumeRecord


def volume_preview_for(
    areas: Sequence[Path],
    volume_vast_id: int,
) -> DestructionPreview:
    """Return what deleting one volume means, from whoever records it."""
    claimed = next(
        (
            record
            for area in areas
            for record in list_records(area, VolumeRecord)
            if record.vast_id == volume_vast_id
        ),
        None,
    )
    if claimed is None:
        return DestructionPreview(
            what=f"volume {volume_vast_id}",
            label=UNCLAIMED,
            detail=(
                "destroying is irreversible; no workflow's records describe "
                "it, so what cached content it holds is not known here"
            ),
        )
    return DestructionPreview(
        what=f"volume {volume_vast_id}",
        label=claimed.label,
        detail=(
            f"on machine {claimed.machine_id}; everything cached on it --- "
            f"the Python environment and the model weights --- goes with it"
        ),
    )
