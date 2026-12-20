"""Turning one answer from vast.ai into data, or into a clear refusal.

vast.ai reports a problem in more than one shape --- sometimes with an error
code, sometimes with only a message, sometimes as plain text --- so what is
extracted here is whatever is actually present, rather than one assumed layout.
Whatever is quoted back has been redacted first.
"""

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING

from compute_ops.core.redaction import summarise
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

FIRST_ERROR_STATUS = 400
MESSAGE_FIELDS = ("msg", "message", "detail")


def decoded_payload(response: HttpResponse, description: str, api_key: str) -> object:
    """Return the data in a successful answer, raising on a refusal."""
    if response.status >= FIRST_ERROR_STATUS:
        raise refusal(response, description, api_key)
    parsed = parse_json(response.body)
    if parsed is None:
        raise MalformedResponseError(description, "the answer was not JSON")
    return parsed


def refusal(
    response: HttpResponse,
    description: str,
    api_key: str,
) -> ApiStatusError:
    """Return the error describing how vast.ai refused a call."""
    parsed = parse_json(response.body)
    code = text_field(parsed, "error")
    detail = message_in(parsed) or response.body
    return ApiStatusError(
        description,
        response.status,
        code,
        summarise(detail, api_key),
    )


def parse_json(body: str) -> object | None:
    """Return a body parsed as JSON, or None when it is not JSON at all."""
    try:
        parsed: object = json.loads(body)
    except json.JSONDecodeError:
        return None
    return parsed


def message_in(parsed: object) -> str | None:
    """Return whichever field vast.ai put its explanation in, if any."""
    for field in MESSAGE_FIELDS:
        message = text_field(parsed, field)
        if message is not None:
            return message
    return None


def text_field(parsed: object, name: str) -> str | None:
    """Return one named string field of a parsed answer, if it holds one."""
    if not isinstance(parsed, Mapping):
        return None
    value = parsed.get(name)
    return value if isinstance(value, str) else None
