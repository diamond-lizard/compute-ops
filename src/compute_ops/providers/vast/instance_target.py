"""Building a connection target out of what vast.ai says about an instance.

The lifecycle layer holds, or can ask for, everything needed to reach an
instance: its qualified identity names the record, and the record carries the
proxy host and port vast.ai handed out. Nothing here discovers those
independently, and a record missing either field is a specific failure naming
the field, because guessing an address is not a recoverable mistake.
"""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.provider_endpoint import login_user
from compute_ops.providers.vast.vast_instances import get_instance
from compute_ops.providers.vast.vast_payloads import (
    Record,
    text_under,
    whole_number_under,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.vast_client import VastClient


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
        user=login_user(record),
    )
