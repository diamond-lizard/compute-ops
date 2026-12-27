"""What one look at an instance found, and what it means for the wait.

Three outcomes end the wait at once, for quite different reasons: the instance
answered, or ssh itself rejected the host key, or the key was still refused
after the retry period. "Not yet", which includes a refusal before then, is
worth going round again for, so it comes back as an ordinary value rather than
as an exception.

This only classifies. Recording what was seen, and any trust in a key, belongs
to the bootstrap steps that run in their own short transactions around the wait.

A refusal counts as hopeless only a long while after the first one seen once
the instance has been reported running. While an instance is still coming up,
its gateway answers the connection and rejects keys before the container exists
for them to be put into, so an early rejection says nothing about whether the
key is right. A refusal before running does not start the count, an unanswered
look in between does not reset it, and the wait's own bound still ends it.
"""

from typing import TYPE_CHECKING, Final

from compute_ops.core.ssh_errors import HostKeyChangedError, SshAuthenticationError
from compute_ops.core.ssh_transport import Probe, Reachability
from compute_ops.core.ssh_wording import shown_detail

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.instance_access import Access

RECORDED_KEY = "the key recorded when it was first connected to"
# How long a refused key is retried, counted from the first refusal seen once
# the instance was reported running. This project's choice, not vast.ai's figure.
REFUSAL_RETRY_SECONDS: Final = 600.0


def check_once(
    access: Access, refused_since: float | None, clock: Callable[[], float]
) -> Probe:
    """Return what was found, its detail made fit to show, or raise if hopeless.

    ``refused_since`` is when a key was first refused after running was reported.
    """
    probe = access.transport.probe(access.target)
    if probe.outcome is Reachability.READY:
        return probe
    seen = Probe(probe.outcome, shown_detail(probe.detail, access.target))
    since = refused_since
    over = since is not None and clock() - since >= REFUSAL_RETRY_SECONDS
    stop_if_hopeless(access, seen, refusal_is_final=over)
    return seen


def stop_if_hopeless(access: Access, probe: Probe, *, refusal_is_final: bool) -> None:
    """Stop waiting for something no amount of waiting will change."""
    if probe.outcome is Reachability.REFUSED and refusal_is_final:
        raise SshAuthenticationError(
            access.target.destination,
            access.target.private_key_path,
            probe.detail,
        )
    if probe.outcome is Reachability.KEY_CHANGED:
        raise HostKeyChangedError(access.instance, RECORDED_KEY, probe.detail)
