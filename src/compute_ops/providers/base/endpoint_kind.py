"""How a provider-reported address reaches an instance."""

from enum import StrEnum


class EndpointKind(StrEnum):
    """Whether the reported address is the machine itself or a proxy for it."""

    DIRECT = "direct"
    PROXY = "proxy"
