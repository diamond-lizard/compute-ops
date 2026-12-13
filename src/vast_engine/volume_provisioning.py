"""Making this workflow a volume on the machine it is about to rent on.

A volume is created in its own right, with its own label and its own attempt
record, and only then attached to the instance being rented. vast.ai will also
create one as part of creating an instance, which is not used here: a volume
made that way cannot be given a name, so nothing would tie it back to the
attempt that made it, and an interrupted attempt could never be traced.

Which machine is not decided here. The operator has already named the offer they
want; this only finds room on that machine and takes the cheapest that has it.
"""

from pathlib import Path

from vast_engine.offer_search import find_volume_offers
from vast_engine.state_records import VolumeRecord
from vast_engine.vast_client import VastClient
from vast_engine.volume_capacity import choose_capacity
from vast_engine.volume_creation import create_labelled_volume


def provision_volume(
    client: VastClient,
    state_dir: Path,
    machine_id: int,
    size_gb: int,
) -> VolumeRecord:
    """Create this workflow's own labelled volume on one particular machine."""
    offers = find_volume_offers(client, machine_id)
    capacity = choose_capacity(offers, machine_id, size_gb)
    return create_labelled_volume(client, state_dir, capacity, size_gb, machine_id)
