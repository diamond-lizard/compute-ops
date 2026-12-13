"""What one look at an instance found, and what it means for the wait.

Three outcomes end the wait immediately, for quite different reasons: the
instance answered, or the host key is not the one first recorded, or the key
was refused once the instance itself was up. Only "not yet" is worth going
round again for, which is why it alone comes back as an ordinary value rather
than as an exception.

A refusal counts as hopeless only after vast.ai has reported the instance
running. While an instance is still coming up, its gateway answers the
connection and rejects keys before the container exists for them to be put
into, so an early rejection says nothing about whether the key is right; a
refusal that outlasts boot does. Waiting past an early one delays at worst,
and the wait's own bound still ends it.
"""

from vast_engine.host_keys import trust_or_verify
from vast_engine.instance_access import Access
from vast_engine.ssh_errors import HostKeyChangedError, SshAuthenticationError
from vast_engine.ssh_transport import Probe, Reachability

RECORDED_KEY = "the key recorded when it was first connected to"


def check_once(access: Access, *, has_been_running: bool) -> tuple[str | None, str]:
    """Return the host key once the instance answers, or None and why not."""
    probe = access.transport.probe(access.target)
    if probe.outcome is Reachability.READY:
        return accepted(access, probe), probe.detail
    stop_if_hopeless(access, probe, has_been_running=has_been_running)
    return None, probe.detail


def accepted(access: Access, probe: Probe) -> str:
    """Record or check the key of an instance that has just answered.

    The first key an instance presents is trusted, because nobody could have
    verified it in advance; every key after that is checked against it.
    """
    record = trust_or_verify(
        access.state_dir,
        access.instance_vast_id,
        probe.fingerprint,
    )
    return record.fingerprint


def stop_if_hopeless(
    access: Access, probe: Probe, *, has_been_running: bool
) -> None:
    """Stop waiting for something no amount of waiting will change."""
    if probe.outcome is Reachability.REFUSED and has_been_running:
        raise SshAuthenticationError(
            access.target.destination,
            access.target.private_key_path,
            probe.detail,
        )
    if probe.outcome is Reachability.KEY_CHANGED:
        raise HostKeyChangedError(access.instance_vast_id, RECORDED_KEY, probe.detail)
