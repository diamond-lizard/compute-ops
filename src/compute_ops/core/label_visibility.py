#!/usr/bin/env python3
# Say when a volume listing cannot vouch for the absence of a label.
"""A volume reported without a name could be the one being looked for."""


class LabelNotVisibleError(Exception):
    """Raised when the account has volumes but reports no name for some of them.

    Absence of a name is not absence of the volume: without a name there is no
    way to tell whether one of them is the one an interrupted attempt created.
    """

    def __init__(self, label: str, volume_count: int) -> None:
        """Record what was being looked for, and how much could not be told apart."""
        self.label = label
        self.volume_count = volume_count
        message = (
            f"cannot tell whether {label} is among your {volume_count} volumes: "
            f"vast.ai reported no name for at least one of them. Check your "
            f"account directly before creating another volume"
        )
        super().__init__(message)
