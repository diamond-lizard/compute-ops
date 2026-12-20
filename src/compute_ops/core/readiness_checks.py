"""What one look at an instance found, and what it means for the wait.

Three outcomes end the wait immediately, for quite different reasons: the
instance answered, or ssh itself rejected the host key, or the key was refused
once the instance itself was up. Only "not yet" is worth going round again for,
which is why it alone comes back as an ordinary value rather than as an
exception.

This only classifies. Recording what was seen, and any trust in a key, belongs
to the bootstrap steps that run in their own short transactions around the wait.

A refusal counts as hopeless only after vast.ai has reported the instance
running. While an instance is still coming up, its gateway answers the
connection and rejects keys before the container exists for them to be put
into, so an early rejection says nothing about whether the key is right; a
refusal that outlasts boot does. Waiting past an early one delays at worst,
and the wait's own bound still ends it.
"""

from typing import TYPE_CHECKING

from compute_ops.core.ssh_errors import HostKeyChangedError, SshAuthenticationError
from compute_ops.core.ssh_transport import Probe, Reachability

if TYPE_CHECKING:
    from compute_ops.core.instance_access import Access

RECORDED_KEY = "the key recorded when it was first connected to"


def check_once(access: Access, *, has_been_running: bool) -> tuple[bool, str]:
    """Return whether the instance answered, and what was seen either way."""
    probe = access.transport.probe(access.target)
    if probe.outcome is Reachability.READY:
        return True, probe.detail
    stop_if_hopeless(access, probe, has_been_running=has_been_running)
    return False, probe.detail


def stop_if_hopeless(access: Access, probe: Probe, *, has_been_running: bool) -> None:
    """Stop waiting for something no amount of waiting will change."""
    if probe.outcome is Reachability.REFUSED and has_been_running:
        raise SshAuthenticationError(
            access.target.destination,
            access.target.private_key_path,
            probe.detail,
        )
    if probe.outcome is Reachability.KEY_CHANGED:
        raise HostKeyChangedError(access.instance, RECORDED_KEY, probe.detail)
