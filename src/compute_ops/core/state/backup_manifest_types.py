#!/usr/bin/env python3
# Field types and base model for the backup manifest; imported, never run.
"""Strict digest, slot-name and identity types with fixed, value-free errors."""

from itertools import pairwise
from typing import Annotated, Final, NoReturn

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

FORMAT_VERSION: Final = 1
MAX_INTEGER: Final = 2**63 - 1
MAX_ENTRIES: Final = 65536


def _fail(code: str, message: str) -> NoReturn:
    """Raise a validation error whose text never includes the offending value."""
    raise PydanticCustomError(code, message)


def _supported(version: int) -> int:
    if version != FORMAT_VERSION:
        _fail("unsupported_version", "Unsupported manifest format version")
    return version


def _nonzero(name: str) -> str:
    if name == "0" * 16:
        _fail("slot_zero", "Slot names are nonzero")
    return name


def require_ascending(keys: list[tuple[str, ...]], code: str) -> None:
    """Raise a value-free error unless the keys are strictly increasing.

    ``code`` prefixes the ``_duplicate`` or ``_unsorted`` error type.
    """
    for earlier, later in pairwise(keys):
        if earlier == later:
            _fail(f"{code}_duplicate", "Entries must be unique")
        if earlier > later:
            _fail(f"{code}_unsorted", "Entries must be sorted")


class Strict(BaseModel):
    """Immutable model that refuses coercion and unknown fields."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


type FormatVersion = Annotated[int, AfterValidator(_supported)]
type Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
type SlotName = Annotated[
    str, StringConstraints(pattern=r"^[0-7][0-9a-f]{15}$"), AfterValidator(_nonzero)
]
type TableName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
type InstallationId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
type Count = Annotated[int, Field(ge=0, le=MAX_INTEGER)]
type Revision = Annotated[int, Field(ge=1, le=MAX_INTEGER)]
type SqliteVersion = Annotated[int, Field(ge=0, le=2**31 - 1)]
