"""The SSH key that reaches a rented instance, checked and registered.

Two things must be true before anything is rented, and both are checked here
rather than discovered later on a machine already costing money: the configured
private key is genuinely there and readable, and the matching public key is
registered with vast.ai.

Registration must come first because vast.ai installs an account's keys as an
instance comes up. The private key never leaves the operator's own machine; only
the public half is ever sent.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.ssh_key_registration import ensure_ssh_key

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.vast_client import VastClient

PUBLIC_KEY_SUFFIX = ".pub"


class SshKeyUnusableError(Exception):
    """Raised when the configured SSH key cannot be used as it stands.

    Never falls back to some other key: which key reaches an instance is an
    explicit setting, and quietly trying a different one would mean an operator
    could not tell which key their instances actually trust.
    """

    def __init__(self, path: Path, reason: str) -> None:
        """Record which key was unusable, and why."""
        self.path = path
        self.reason = reason
        super().__init__(f"the configured SSH key at {path} {reason}")


def check_private_key(path: Path) -> Path:
    """Return the configured private key path, having confirmed it is readable."""
    if not path.exists():
        raise SshKeyUnusableError(path, "does not exist")
    if not path.is_file():
        raise SshKeyUnusableError(path, "is not a file")
    try:
        path.read_bytes()
    except OSError as error:
        raise SshKeyUnusableError(path, f"could not be read: {error}") from error
    return path


def public_key_path(private_key_path: Path) -> Path:
    """Return where the public half of a configured private key lives."""
    return private_key_path.with_name(private_key_path.name + PUBLIC_KEY_SUFFIX)


def read_public_key(private_key_path: Path) -> str:
    """Return the public half of the configured key, as text to register."""
    path = public_key_path(private_key_path)
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise SshKeyUnusableError(path, f"could not be read: {error}") from error


def prepare_ssh_access(client: VastClient, private_key_path: Path) -> None:
    """Check the private key and register the public one, in that order.

    Done before an instance exists, since a key registered afterwards may never
    reach an instance that is already running. A key the account already has
    counts as done: what matters is that it is there, not who put it there.
    """
    check_private_key(private_key_path)
    ensure_ssh_key(client, read_public_key(private_key_path))
