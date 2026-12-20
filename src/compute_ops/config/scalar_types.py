#!/usr/bin/env python3
# Validate scalar settings with strict Pydantic input types.
"""Do not coerce strings, booleans, null or non-finite numbers into settings."""

from typing import Annotated

from pydantic import Field, TypeAdapter

_INTEGER: TypeAdapter[int] = TypeAdapter(Annotated[int, Field(gt=0)])
_NUMBER: TypeAdapter[float] = TypeAdapter(
    Annotated[float, Field(gt=0, allow_inf_nan=False)]
)
_TEXT: TypeAdapter[str] = TypeAdapter(str)


def positive_integer(value: object) -> int:
    """Read a strictly typed positive integer."""
    return _INTEGER.validate_python(value, strict=True)


def positive_number(value: object) -> float:
    """Read a positive finite number, accepting numeric integers too."""
    return _NUMBER.validate_python(value, strict=True)


def nonblank_text(value: object) -> str:
    """Require text with content without trimming meaningful spaces."""
    text = _TEXT.validate_python(value, strict=True)
    if not text.strip():
        message = "blank text"
        raise ValueError(message)
    return text
