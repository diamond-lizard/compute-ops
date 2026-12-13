"""Turning records into the commands an operator can act on directly.

Status listings and finished launches alike tell the operator how to reach
an instance and how to copy a run's output back --- built from what the
records already hold: connection details, the configured key, and what the
run was asked to produce. Nothing here runs those commands itself.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.config_schema import GenericConfig
from vast_engine.host_keys import known_hosts_dir
from vast_engine.instance_target import target_for_instance, target_for_record
from vast_engine.openssh_transport import OpenSshTransport
from vast_engine.reach_commands import fetch_command, reach_command
from vast_engine.reconcile_sources import claiming
from vast_engine.run_records import list_runs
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
        return {"reach": None, "fetch": None}
    area = claimed[0]
    target = target_for_record(full.ssh_private_key_path, instance_vast_id, record)
    known_hosts = OpenSshTransport(known_hosts_dir(area)).known_hosts_for(target)
    return commands_for_target(
        target,
        known_hosts,
        _latest_template(area, instance_vast_id),
    )


def commands_for(
    client: VastClient,
    full: GenericConfig,
    area: Path,
    instance_vast_id: int,
    output_template: str | None,
) -> dict[str, str | None]:
    """Return both commands for one instance whose owning area is known."""
    target = target_for_instance(client, full.ssh_private_key_path, instance_vast_id)
    known_hosts = OpenSshTransport(known_hosts_dir(area)).known_hosts_for(target)
    return commands_for_target(target, known_hosts, output_template)


def commands_for_target(
    target: SshTarget,
    known_hosts: Path,
    output_template: str | None,
) -> dict[str, str | None]:
    """Return both commands once the target and known-hosts file are at hand."""
    return {
        "reach": reach_command(target, known_hosts),
        "fetch": (
            None
            if output_template is None
            else fetch_command(target, known_hosts, output_template)
        ),
    }


def _latest_template(area: Path, instance_vast_id: int) -> str | None:
    """Return the newest run's output template for one instance, if any."""
    for record in list_runs(area):
        if record.instance_vast_id == instance_vast_id:
            template = record.requested.get("output_template")
            return template if isinstance(template, str) else None
    return None
