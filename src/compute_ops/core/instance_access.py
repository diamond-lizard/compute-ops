"""One instance and how to reach it.

These always travel together --- there is no reaching an instance without a
transport, and no transport without a target --- so they are one value rather
than two arguments threaded through everything that touches an instance. What
is trusted about the instance lives in the installation's pin state, never
here.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.ssh_transport import SshTransport
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget


@dataclass(frozen=True)
class Access:
    """Everything needed to reach one instance."""

    transport: SshTransport
    target: SshTarget

    @property
    def instance(self) -> ResourceId:
        """Return the provider-qualified instance this access belongs to."""
        return self.target.instance
