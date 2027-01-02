"""The SSH key that reaches a rented instance, checked and read.

The configured private key has to be genuinely there and readable before anything
is rented, rather than found wanting later on a machine already costing money.
The matching public key has to be registered with vast.ai: the operator registers
it, and this project only reads the registration. The private key never leaves
the operator's own machine.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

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
    """Return the public half of the configured key, as text."""
    path = public_key_path(private_key_path)
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise SshKeyUnusableError(path, f"could not be read: {error}") from error
