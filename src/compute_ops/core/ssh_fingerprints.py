"""Reading back the host key an instance actually presented.

ssh writes the key it accepted into the known-hosts file it was pointed at, and
ssh-keygen turns that into the fingerprint people compare. Reading it back that
way, rather than parsing ssh's own chatter, means the fingerprint recorded is
exactly the one ssh will check against next time.

Nothing here ever answers with an empty string for "unknown": a file that
cannot be read, or whose output is not made of fingerprints, is a refusal, and
how many keys are acceptable is for the caller that receives them to decide.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner

KEYGEN_COMMAND = "ssh-keygen"
FINGERPRINT_MARKER = "SHA256:"


class FingerprintError(ValueError):
    """Raised when a known-hosts file cannot be turned into fingerprints."""


@dataclass(frozen=True, slots=True)
class KeygenReader:
    """Reads a known-hosts file's fingerprints with ssh-keygen.

    Callable with a path and returning one fingerprint per key line, which is
    what the state layer's pin reading expects of its injected reader.
    """

    run: CommandRunner

    def __call__(self, known_hosts: Path) -> tuple[str, ...]:
        """Return every fingerprint in the file, or raise rather than guess."""
        result = self.run([KEYGEN_COMMAND, "-l", "-f", str(known_hosts)])
        if result.status != 0:
            message = f"ssh-keygen could not read the known-hosts file: {result.stderr}"
            raise FingerprintError(message.strip())
        return fingerprints_in(result.stdout.splitlines())


def fingerprints_in(lines: Sequence[str]) -> tuple[str, ...]:
    """Return one fingerprint per line of ssh-keygen's output.

    Each line reads like ``256 SHA256:abc... host (ED25519)``. A blank line is
    skipped; any other line without a fingerprint makes the whole output
    malformed, since a key that cannot be read is not a key that can be trusted.
    """
    found: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        field = fingerprint_field(line)
        if not field:
            message = f"not a fingerprint line: {line.strip()!r}"
            raise FingerprintError(message)
        found.append(field)
    return tuple(found)


def fingerprint_field(line: str) -> str:
    """Return the fingerprint within one line of output, if it holds one."""
    return next(
        (field for field in line.split() if field.startswith(FINGERPRINT_MARKER)),
        "",
    )
