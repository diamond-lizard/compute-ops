"""Build status reach commands and optional library copy-back instructions.

Commands come only from a pin that proves current for the instance and its
endpoint; otherwise every command is None. Rendering never creates, reads
into or changes any file.
"""

from typing import TYPE_CHECKING

from vast_engine.instance_target import target_for_instance, target_for_record
from vast_engine.reach_commands import fetch_command, reach_command
from vast_engine.usable_known_hosts import PinLookup, usable_known_hosts

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.config_schema import GenericConfig
    from vast_engine.identity import ResourceId
    from vast_engine.ssh_target import SshTarget
    from vast_engine.vast_client import VastClient
    from vast_engine.vast_payloads import Record


def instance_commands(
    full: GenericConfig,
    pins: PinLookup,
    instance: ResourceId,
    record: Record,
) -> dict[str, str | None]:
    """Return how to reach one instance whose vast.ai record is already read."""
    target = target_for_record(full.ssh_private_key_path, instance, record)
    return commands_for_target(target, usable_known_hosts(pins, target))


def commands_for(
    client: VastClient,
    full: GenericConfig,
    pins: PinLookup,
    instance: ResourceId,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Look up an instance and build its commands from the selected root's pin."""
    target = target_for_instance(client, full.ssh_private_key_path, instance)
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
