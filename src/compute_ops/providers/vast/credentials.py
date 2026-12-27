"""Reading the vast.ai API key from `pass`, at the moment it is used.

The key is never written into configuration or into this repository: what
configuration holds is the *name* of the entry `pass` keeps the key under.

This is deliberately separate from the client that uses the key. The client
takes the key as an ordinary argument, so constructing one never runs `pass`,
and a test never needs a password store to exist.
"""

from compute_ops.core.command_runner import CommandResult, CommandRunner, run_command
from compute_ops.core.credential_errors import (
    EmptyEntryError,
    EntryUnreadableError,
    PassUnavailableError,
)

# The name of the program that holds the key, never a key itself; a checker
# looking for hardcoded credentials cannot tell the difference on its own.
PASS_COMMAND = "pass"  # noqa: S105


def read_api_key(entry: str, run: CommandRunner = run_command) -> str:
    """Return the vast.ai API key `pass` holds at a given entry name.

    Fails, naming the entry, when `pass` is not installed, the store has not
    been initialised, the entry does not exist, or the entry is empty --- rather
    than continuing with nothing and reporting a confusing authentication error
    from vast.ai much later.
    """
    result = show_entry(entry, run)
    if result.status != 0:
        raise EntryUnreadableError(entry, first_line(result.stderr))
    key = first_line(result.stdout)
    if not key:
        raise EmptyEntryError(entry)
    if "\ufffd" in key:  # a byte which was not text; never send a guess
        raise EntryUnreadableError(entry, "its first line is not valid text")
    return key


def show_entry(entry: str, run: CommandRunner) -> CommandResult:
    """Ask `pass` for one entry, reporting a missing `pass` as such."""
    try:
        return run([PASS_COMMAND, "show", entry])
    except FileNotFoundError as error:
        raise PassUnavailableError(PASS_COMMAND) from error


def first_line(text: str) -> str:
    """Return the first line of some output, stripped of surrounding space.

    A `pass` entry conventionally holds the secret on its first line, with
    anything else that belongs with it on the lines below.
    """
    return text.strip().splitlines()[0].strip() if text.strip() else ""
