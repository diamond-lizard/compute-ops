"""Look up the recorded label and machine for a volume deletion preview."""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.destroy_preview import UNCLAIMED, DestructionPreview, volume_preview
from vast_engine.record_store import list_records
from vast_engine.state_records import VolumeRecord


def volume_preview_for(
    areas: Sequence[Path],
    volume_vast_id: int,
) -> DestructionPreview:
    """Use the first matching record, or explicitly report its absence."""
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
        return volume_preview(volume_vast_id, UNCLAIMED, None)
    return volume_preview(volume_vast_id, claimed.label, claimed.machine_id)
