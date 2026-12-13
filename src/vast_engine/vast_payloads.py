"""Reading the parts of an answer this project actually depends on.

Each helper says which call it is reading for, so that a shape vast.ai has
changed is reported as a specific missing field in a specific answer rather than
as a bare key error somewhere far from the call that caused it.
"""

from collections.abc import Mapping, Sequence

from vast_engine.vast_errors import MalformedResponseError

Record = Mapping[str, object]


def records_under(payload: object, key: str, description: str) -> list[Record]:
    """Return the list of records an answer holds under one key."""
    value = field_under(payload, key, description)
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        raise MalformedResponseError(description, f"'{key}' is not a list")
    return [record for record in value if isinstance(record, Mapping)]


def record_under(payload: object, key: str, description: str) -> Record:
    """Return the single record an answer holds under one key."""
    value = field_under(payload, key, description)
    if not isinstance(value, Mapping):
        raise MalformedResponseError(description, f"'{key}' is not a record")
    return value


def optional_record_under(
    payload: object,
    key: str,
    description: str,
) -> Record | None:
    """Return the single record an answer holds under one key, or None.

    Used where absence is ordinary rather than wrong: asked about an
    identifier nothing answers for, vast.ai succeeds with that key set
    to null rather than refusing, and an instance can vanish outside
    this system's control at any moment. A key missing outright stays a
    malformed answer, since nothing observed of the API omits it.
    """
    if (
        isinstance(payload, Mapping)
        and key in payload
        and payload[key] is None
    ):
        return None
    return record_under(payload, key, description)


def whole_number_under(payload: object, key: str, description: str) -> int:
    """Return an integer an answer holds under one key.

    A boolean is refused rather than accepted as 0 or 1, which Python would
    otherwise allow, since no identifier is ever really a boolean.
    """
    value = field_under(payload, key, description)
    if isinstance(value, bool) or not isinstance(value, int):
        raise MalformedResponseError(description, f"'{key}' is not a whole number")
    return value


def text_under(payload: object, key: str, description: str) -> str:
    """Return a string an answer holds under one key."""
    value = field_under(payload, key, description)
    if not isinstance(value, str):
        raise MalformedResponseError(description, f"'{key}' is not text")
    return value


def optional_text_under(payload: object, key: str) -> str | None:
    """Return a string an answer may hold under one key, or None.

    Used where absence is ordinary rather than wrong, as with the pagination
    cursor that is simply missing on the last page.
    """
    if not isinstance(payload, Mapping):
        return None
    value = payload.get(key)
    return value if isinstance(value, str) else None


def optional_number(record: Record, key: str) -> float | None:
    """Return a numeric field, or None where vast.ai reported none."""
    value = record.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def field_under(payload: object, key: str, description: str) -> object:
    """Return one named field of an answer, or say which one was missing."""
    if not isinstance(payload, Mapping):
        raise MalformedResponseError(description, "the answer was not a record")
    if key not in payload:
        raise MalformedResponseError(description, f"no '{key}' in the answer")
    return payload[key]
