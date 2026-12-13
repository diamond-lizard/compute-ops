"""Reading back the host key an instance actually presented.

ssh writes the key it accepted into the known-hosts file it was pointed at, and
ssh-keygen turns that into the fingerprint people compare. Reading it back that
way, rather than parsing ssh's own chatter, means the fingerprint recorded is
exactly the one ssh will check against next time.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.command_runner import CommandRunner

KEYGEN_COMMAND = "ssh-keygen"
FINGERPRINT_MARKER = "SHA256:"


def read_fingerprint(known_hosts: Path, run: CommandRunner) -> str:
    """Return the fingerprint recorded for an instance, or an empty string.

    An empty string means the fingerprint could not be read at all --- which is
    reported as such rather than as a mismatch, since not knowing a key and
    finding a different one are very different things.
    """
    if not known_hosts.exists():
        return ""
    result = run([KEYGEN_COMMAND, "-l", "-f", str(known_hosts)])
    if result.status != 0:
        return ""
    return fingerprint_in(result.stdout.splitlines())


def fingerprint_in(lines: Sequence[str]) -> str:
    """Return the first fingerprint among ssh-keygen's lines of output.

    Each line reads like ``256 SHA256:abc... host (ED25519)``, and an instance
    may present more than one key type; the first is what ssh itself offered.
    """
    for line in lines:
        found = fingerprint_field(line)
        if found:
            return found
    return ""


def fingerprint_field(line: str) -> str:
    """Return the fingerprint within one line of output, if it holds one."""
    return next(
        (field for field in line.split() if field.startswith(FINGERPRINT_MARKER)),
        "",
    )
