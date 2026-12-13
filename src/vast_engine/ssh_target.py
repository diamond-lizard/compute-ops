"""Where a rented instance is reached, and with what.

vast.ai puts an instance behind a proxy host and a port it hands out, and
recycles both between instances, so the address alone never identifies the
machine at the other end. The instance's own identifier travels with the address
for exactly that reason: it is what a remembered host key belongs to.

The key is an explicit path from the operator's configuration, and it is the
only key ever offered. Nothing here discovers or guesses a key.
"""

from dataclasses import dataclass
from pathlib import Path

DEFAULT_USER = "root"


@dataclass(frozen=True)
class SshTarget:
    """One instance, as something to connect to."""

    instance_vast_id: int
    host: str
    port: int
    private_key_path: Path
    user: str = DEFAULT_USER

    @property
    def destination(self) -> str:
        """Return the user and host in the form ssh itself expects."""
        return f"{self.user}@{self.host}"
