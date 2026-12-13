"""Errors raised when the vast.ai API key cannot be obtained.

Every one of these names the entry that could not be read, never anything read
from it. `pass` reports a missing entry or a failed decryption without ever
echoing a stored value, so quoting its own complaint is safe; a value it did
return is never quoted anywhere.
"""


class CredentialError(Exception):
    """Base class for every failure to obtain the vast.ai API key."""


class PassUnavailableError(CredentialError):
    """Raised when `pass` itself is not installed or not on the path."""

    def __init__(self, command: str) -> None:
        """Record the program that could not be run."""
        self.command = command
        message = (
            f"'{command}' is not installed, or not on your path; speakjump-ops "
            f"reads your vast.ai API key from it"
        )
        super().__init__(message)


class EntryUnreadableError(CredentialError):
    """Raised when `pass` could not produce the entry that was asked for.

    Covers a store that has never been initialised, an entry that does not
    exist, and a decryption that failed, because `pass` distinguishes these in
    its own message and repeating that message says more than guessing would.
    """

    def __init__(self, entry: str, reason: str) -> None:
        """Record which entry could not be read, and what `pass` said."""
        self.entry = entry
        self.reason = reason
        message = f"could not read your vast.ai API key from `pass` entry '{entry}'"
        super().__init__(f"{message}: {reason}" if reason else message)


class EmptyEntryError(CredentialError):
    """Raised when the entry exists but holds nothing.

    Refused here rather than being sent to vast.ai, which would answer with an
    authentication error that points at the wrong problem entirely.
    """

    def __init__(self, entry: str) -> None:
        """Record which entry was empty."""
        self.entry = entry
        message = f"`pass` entry '{entry}' is empty; it should hold your vast.ai key"
        super().__init__(message)
