"""Where a rented instance is reached, and with what.

vast.ai puts an instance behind a proxy host and a port it hands out, and
recycles both between instances, so the address alone never identifies the
machine at the other end. The instance's own provider-qualified identity
travels with the address for exactly that reason: it is what a recorded host
key belongs to.

The key is an explicit path from the operator's configuration, and it is the
only key ever offered. Nothing here discovers or guesses a key.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId

DEFAULT_USER = "root"


@dataclass(frozen=True)
class SshTarget:
    """One instance, as something to connect to."""

    instance: ResourceId
    host: str
    port: int
    private_key_path: Path
    user: str = DEFAULT_USER

    @property
    def destination(self) -> str:
        """Return the user and host in the form ssh itself expects."""
        return f"{self.user}@{self.host}"

    @property
    def endpoint(self) -> str:
        """Return the address a recorded host key is bound to."""
        return f"{self.host}:{self.port}"
