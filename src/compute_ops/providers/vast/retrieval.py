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
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.endpoint_check import judge_instance
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.restored_status import (
    InstanceUnobservedError,
    observe_instance,
    restored_fields,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.report_instance_source import ReportRun


def commands_for(
    run: ReportRun,
    key_path: Path,
    pins: PinLookup,
    instance: ResourceId,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Look up an instance and build its commands from the selected root's pin.

    ``run`` carries the reads and the account proof, asked once and only for a
    restored pin, whose saved commands are shown with an endpoint check that is
    never ``confirmed`` without it. An unreadable instance raises unless such a
    pin is at stake, and a record without an exact endpoint gives no command.
    """
    restored = restored_pin(pins, instance, key_path)
    found, failed = observe_instance(
        run.source, instance, tolerate=restored is not None
    )
    if restored is not None:
        verdict = judge_instance(
            restored,
            found,
            lookup_failed=failed,
            local=pins.proof,
            account=run.account,
        )
        return restored_fields(restored, verdict, remote_path)
    if found is None:
        raise InstanceAbsentError(native_number(instance.native_id))
    if found.endpoint is None:
        raise InstanceUnobservedError(instance, Inconclusive.INCOMPLETE_INVENTORY)
    target = SshTarget(instance, *found.endpoint, key_path)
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
