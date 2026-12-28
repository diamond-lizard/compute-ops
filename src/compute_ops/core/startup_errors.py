#!/usr/bin/env python3
# Imported by a provider's startup waits: it says that a startup has failed.
"""The error for an instance whose provider reports that it will not start."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.last_report import LastReport
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.ssh_errors import SshError
from compute_ops.core.ssh_wording import shown_line

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId


class InstanceStartupFailedError(SshError):
    """Raised when the provider reports that an instance's startup has failed."""

    def __init__(self, instance: ResourceId, status: str, message: str) -> None:
        """Record which instance failed and what the provider said about it.

        Both values are untrusted and escaped. The message is also cut short, and
        its IP addresses, ``port N`` numbers and ports directly after an address
        are replaced; host names are not detected. An empty message is left out.
        """
        self.instance = instance
        self.said = LastReport(status, message)  # unmasked, never to be shown
        said = f"status {line_safe(status) or 'not given'}"
        if message:
            said = f"{said}: {shown_line(message)}"
        self.cause = (
            f"; the provider reports that startup failed ({said}); "
            "try an offer on another machine"
        )
        super().__init__(
            f"instance {qualified(instance)} did not start{self.cause}",
        )
