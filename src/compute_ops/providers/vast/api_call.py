"""One vast.ai call, described apart from how it is carried out.

Describing a call as data rather than as a method keeps the endpoints in one
readable place, and keeps the client that performs them free of any knowledge of
which endpoint is which. The description travels with the call so that a retry
notice or an error can say what was being attempted in words an operator
recognises, without ever quoting a credential.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.providers.base.call_kinds import CallKind


@dataclass(frozen=True)
class ApiCall:
    """What to ask vast.ai for, and how safe the asking is to repeat."""

    kind: CallKind
    method: str
    path: str
    description: str
    query: Mapping[str, str] = field(default_factory=dict)
    payload: Mapping[str, object] | None = None
