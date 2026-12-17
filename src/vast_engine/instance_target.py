"""Building a connection target out of what vast.ai says about an instance.

The lifecycle layer holds, or can ask for, everything needed to reach an
instance: its qualified identity names the record, and the record carries the
proxy host and port vast.ai handed out. Nothing here discovers those
independently, and a record missing either field is a specific failure naming
the field, because guessing an address is not a recoverable mistake.
"""

from typing import TYPE_CHECKING

from vast_engine.instance_names import qualified
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.native_ids import native_number
from vast_engine.ssh_target import SshTarget
from vast_engine.vast_instances import get_instance
from vast_engine.vast_payloads import Record, text_under, whole_number_under

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.identity import ResourceId
    from vast_engine.vast_client import VastClient


def target_for_instance(
    client: VastClient,
    private_key_path: Path,
    instance: ResourceId,
) -> SshTarget:
    """Return where to reach one instance, from vast.ai's own answer."""
    vast_id = native_number(instance.native_id)
    record = get_instance(client, vast_id)
    if record is None:
        raise InstanceAbsentError(vast_id)
    return target_for_record(private_key_path, instance, record)


def target_for_record(
    private_key_path: Path,
    instance: ResourceId,
    record: Record,
) -> SshTarget:
    """Return where to reach one instance whose vast.ai record is at hand."""
    description = f"connecting to instance {qualified(instance)}"
    return SshTarget(
        instance=instance,
        host=text_under(record, "ssh_host", description),
        port=whole_number_under(record, "ssh_port", description),
        private_key_path=private_key_path,
    )
