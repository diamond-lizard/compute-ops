"""Turning one answer from vast.ai into data, or into a clear refusal.

vast.ai reports a problem in more than one shape --- sometimes with an error
code, sometimes with only a message, sometimes as plain text --- so what is
extracted here is whatever is actually present, rather than one assumed layout.
Whatever is quoted back has been redacted first.
"""

import json
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from http import HTTPStatus
from typing import TYPE_CHECKING

from compute_ops.core.redaction import summarise
from compute_ops.providers.vast.reply_text import showing, shown_reply
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

MESSAGE_FIELDS = ("msg", "message", "detail")


def decoded_payload(response: HttpResponse, description: str, api_key: str) -> object:
    """Return the data in a successful answer, raising on a refusal."""
    if not HTTPStatus.OK <= response.status < HTTPStatus.MULTIPLE_CHOICES:
        raise refusal(response, description, api_key)
    parsed = parse_json(response.body)
    if parsed is None:
        error = MalformedResponseError(description, "the answer was not JSON")
        raise showing(error, shown_reply(response.status, response.body))
    return parsed


def new_contract_in(parsed: object) -> str | None:
    """Return only a positive whole ``new_contract``, never anything beside it.

    A damaged or refused create reply can hold a secret, so nothing else of it
    is kept. Only an instance create may treat the number as a candidate.
    """
    value = parsed.get("new_contract") if isinstance(parsed, Mapping) else None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return str(value)


def refusal(response: HttpResponse, description: str, api_key: str) -> ApiStatusError:
    """Return the error describing how vast.ai refused a call."""
    parsed = parse_json(response.body)
    code = text_field(parsed, "error")
    detail = message_in(parsed) or response.body.decode("utf-8", errors="replace")
    error = ApiStatusError(
        description,
        response.status,
        code,
        summarise(detail, api_key),
    )
    error.new_contract = new_contract_in(parsed)
    return showing(error, shown_reply(response.status, response.body))


def _reject_constant(_value: str) -> None:
    message = "Non-finite numbers are not JSON"
    raise ValueError(message)


def parse_json(body: bytes) -> object | None:
    """Decode valid UTF-8 JSON without rounding prices through binary floats."""
    try:
        parsed: object = json.loads(
            body.decode("utf-8"), parse_float=Decimal, parse_constant=_reject_constant
        )
    except InvalidOperation, ValueError, RecursionError:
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
