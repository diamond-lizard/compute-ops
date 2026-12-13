"""One instance, how to reach it, and where what is known about it is kept.

These three always travel together --- there is no reaching an instance without
a transport, no transport without a target, and no trusting what answers without
the records the host key is remembered in --- so they are one value rather than
three arguments threaded through everything that touches an instance.
"""

from dataclasses import dataclass
from pathlib import Path

from vast_engine.ssh_target import SshTarget
from vast_engine.ssh_transport import SshTransport


@dataclass(frozen=True)
class Access:
    """Everything needed to reach one instance and to know it is the same one."""

    transport: SshTransport
    target: SshTarget
    state_dir: Path

    @property
    def instance_vast_id(self) -> int:
        """Return the instance this access belongs to."""
        return self.target.instance_vast_id
