#!/usr/bin/env python3
# Cross between vast.ai's whole-number IDs and the opaque native IDs of state.
"""An ID crosses only when it round-trips exactly, never by inference."""


class NativeIdError(ValueError):
    """Raised when an identifier cannot cross the boundary without changing."""

    def __init__(self, value: object) -> None:
        """Record the identifier that was refused."""
        self.value = value
        super().__init__(f"cannot use {value!r} as an identifier without altering it")


def native_text(value: object) -> str:
    """Return the opaque text for a whole-number ID, refusing anything else."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise NativeIdError(value)
    return str(value)


def native_number(text: str) -> int:
    """Return the whole number a native ID names, only when it round-trips."""
    try:
        value = int(text)
    except ValueError:
        raise NativeIdError(text) from None
    if str(value) != text or value < 0:
        raise NativeIdError(text)
    return value
