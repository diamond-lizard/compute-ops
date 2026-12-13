"""Build status reach commands and optional library copy-back instructions."""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.config_schema import GenericConfig
from vast_engine.host_keys import known_hosts_dir
from vast_engine.instance_target import target_for_instance, target_for_record
from vast_engine.openssh_transport import OpenSshTransport
from vast_engine.reach_commands import fetch_command, reach_command
from vast_engine.reconcile_sources import claiming
from vast_engine.ssh_target import SshTarget
from vast_engine.vast_client import VastClient
from vast_engine.vast_payloads import Record


def instance_commands(
    full: GenericConfig,
    areas: Sequence[Path],
    instance_vast_id: int,
    record: Record,
) -> dict[str, str | None]:
    """Return how to reach one instance whose vast.ai record is already read."""
    claimed = claiming(areas, instance_vast_id)
    if claimed is None:
        return {"reach": None}
    area = claimed[0]
    target = target_for_record(full.ssh_private_key_path, instance_vast_id, record)
    known_hosts = OpenSshTransport(known_hosts_dir(area)).known_hosts_for(target)
    return commands_for_target(target, known_hosts)


def commands_for(
    client: VastClient,
    full: GenericConfig,
    area: Path,
    instance_vast_id: int,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Look up an instance and build commands for its owning area."""
    target = target_for_instance(client, full.ssh_private_key_path, instance_vast_id)
    known_hosts = OpenSshTransport(known_hosts_dir(area)).known_hosts_for(target)
    return commands_for_target(target, known_hosts, remote_path)


def commands_for_target(
    target: SshTarget,
    known_hosts: Path,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Include copy-back only when the caller supplies a remote path."""
    commands: dict[str, str | None] = {"reach": reach_command(target, known_hosts)}
    if remote_path:
        commands["fetch"] = fetch_command(target, known_hosts, remote_path)
    return commands
