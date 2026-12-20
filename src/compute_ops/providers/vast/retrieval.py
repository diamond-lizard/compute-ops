"""Build status reach commands and optional library copy-back instructions.

A pin recorded by this installation that proves current for the instance and
its endpoint gives its commands; otherwise every command is None. A pin carried
forward by a restore is judged locally by ``restored_pin`` and shown with its
saved address and key whatever the provider reports; the endpoint check says
how the provider's answer compared at that moment. Rendering never creates,
reads into or changes any file.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.core.reach_commands import fetch_command, reach_command
from compute_ops.core.restored_pin import restored_pin
from compute_ops.core.usable_known_hosts import PinLookup, usable_known_hosts
from compute_ops.providers.vast.endpoint_check import judge_endpoint
from compute_ops.providers.vast.fresh_account import AccountCheck
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.instance_target import target_for_record
from compute_ops.providers.vast.restored_status import read_instance, restored_fields

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.config_schema import GenericConfig
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def instance_commands(
    full: GenericConfig,
    pins: PinLookup,
    instance: ResourceId,
    record: Record,
) -> dict[str, str | None]:
    """Return how to reach one instance whose vast.ai record is already read.

    A restored pin gives no command here; status and ``commands_for`` handle it.
    """
    target = target_for_record(full.ssh_private_key_path, instance, record)
    return commands_for_target(target, usable_known_hosts(pins, target))


def commands_for(  # noqa: PLR0913
    client: VastClient,
    full: GenericConfig,
    pins: PinLookup,
    instance: ResourceId,
    remote_path: str | None = None,
    *,
    verify: AccountVerifier | None = None,
) -> dict[str, str | None]:
    """Look up an instance and build its commands from the selected root's pin.

    ``verify`` is the checked connection's account verifier, called once with
    ``client`` and only for a restored pin, whose saved commands are shown with
    an endpoint check that is never ``confirmed`` without it.
    """
    restored = restored_pin(pins, instance, full.ssh_private_key_path)
    vast_id = native_number(instance.native_id)
    record, failed = read_instance(client, vast_id, tolerate=restored is not None)
    if restored is not None:
        verdict = judge_endpoint(
            restored,
            record,
            lookup_failed=failed,
            local=pins.proof,
            account=AccountCheck(client, verify),
        )
        return restored_fields(restored, verdict, remote_path)
    if record is None:
        raise InstanceAbsentError(vast_id)
    target = target_for_record(full.ssh_private_key_path, instance, record)
    return commands_for_target(target, usable_known_hosts(pins, target), remote_path)


def commands_for_target(
    target: SshTarget,
    known_hosts: Path | None,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Include copy-back only when the caller supplies a remote path.

    ``known_hosts`` is the path of a pin already proven current, or None.
    """
    commands: dict[str, str | None] = {"reach": reach_command(target, known_hosts)}
    if remote_path:
        commands["fetch"] = fetch_command(target, known_hosts, remote_path)
    return commands
