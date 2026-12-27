"""What vast.ai currently says about one instance, and nothing more.

The state label and activity message are read together and handed to whoever
asked; the startup waits decide which reports mean that a startup has failed.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.reported_terms import reported_terms
from compute_ops.providers.vast.vast_instances import get_instance

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.reported_terms import Report
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

RUNNING = "running"


class InstanceAbsentError(Exception):
    """Raised when the account has stopped listing an instance entirely.

    No state report can follow from an identifier the account no longer
    knows, so anything waiting on one cannot succeed and should say so
    at once rather than time out.
    """

    def __init__(
        self,
        instance_vast_id: int,
        guidance: str = "",
        *,
        sees_every_instance: bool = False,
    ) -> None:
        """Record the absent identifier, advice and what the key is shown to see."""
        self.instance_vast_id = instance_vast_id
        self.sees_every_instance = sees_every_instance
        super().__init__(
            f"instance {instance_vast_id} is not on vast.ai's account{guidance}"
        )


def absent_for_destroy(
    instance_vast_id: int,
    command_name: str,
    *,
    closed: bool = False,
    sees_every_instance: bool = False,
) -> InstanceAbsentError:
    """Refuse to destroy an instance the account does not list, and say what next.

    ``closed`` says its pending deletion has just been closed without sending
    anything. Either way the stale record is discarded by forgetting it.
    """
    outcome = (
        "nothing was sent, and its pending deletion is now closed"
        if closed
        else "there is nothing to destroy"
    )
    return InstanceAbsentError(
        instance_vast_id,
        f"; {outcome}. If reconciliation reports a stale record for it, "
        f"discard it with '{command_name} forget --instance vast:{instance_vast_id}'",
        sees_every_instance=sees_every_instance,
    )


def reported_state(instance: Record) -> str:
    """Return the state vast.ai currently reports for an instance."""
    value = instance.get("actual_status")
    return value if isinstance(value, str) else ""


def status_message(instance: Record) -> str:
    """Return whatever explanation vast.ai attached to an instance's state."""
    value = instance.get("status_msg")
    return value.strip() if isinstance(value, str) else ""


def observed(
    client: VastClient,
    instance_vast_id: int,
    heard: Report,
    shown: Callable[[str, str], None],
) -> tuple[str, str] | None:
    """Return vast.ai's state label and activity message, or None if absent.

    The wait this feeds shows both values and judges them. Only for a record
    that names this instance is ``heard`` told the terms and ``shown`` both.
    """
    instance = get_instance(client, instance_vast_id)
    if instance is None:
        return None
    if instance.get("id") == instance_vast_id:
        heard(reported_terms(instance))
        shown(reported_state(instance), status_message(instance))
    return reported_state(instance), status_message(instance)
