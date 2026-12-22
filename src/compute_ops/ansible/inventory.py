#!/usr/bin/env python3
# Turn one report's trusted connection into the inventory bridge's variables.
"""Import ``extra_vars`` with a report; nothing here reads, runs or contacts.

The connection is one trusted snapshot taken when the report was built. It does
not promise that the provider still assigns the same endpoint.
"""

import shlex
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.report_recovery_types import RecoveryReport
    from compute_ops.providers.base.identity import ResourceId

# ssh expands these inside an identity path instead of taking it literally.
_EXPANDED = ("%", "${")
# Ansible would evaluate these instead of passing the text through.
_TEMPLATED = ("{{", "{%", "{#")


class InventoryRefusedError(ValueError):
    """The report holds no connection that may be handed to Ansible."""


def _require_literal_key(key: Path) -> None:
    """Refuse a key path that ssh or Ansible would not pass through unchanged."""
    text = str(key)
    if (
        not key.is_absolute()
        or not text.isprintable()
        or text != text.strip()
        or any(token in text for token in _EXPANDED)
    ):
        message = f"Refusing an unsafe private key path: {text!r}"
        raise InventoryRefusedError(message)


def extra_vars(report: RecoveryReport, instance: ResourceId) -> dict[str, str | int]:
    """Return the variables that add ``instance`` to the Ansible inventory.

    The instance must be listed as owned and recorded with a connection whose
    saved host key is proven for the reported endpoint. The strict ssh options,
    including the private key, are passed on exactly as the report built them.

    Raises ``InventoryRefusedError`` otherwise.
    """
    name = qualified(instance)
    found = next(
        (
            row.connection
            for row in report.resources
            if row.kind is ResourceKind.INSTANCE
            and row.ref == instance
            and row.owned
            and row.recorded
        ),
        None,
    )
    if (
        found is None
        or not found.host_key_recorded
        or found.options is None
        or found.known_hosts is None
    ):
        message = f"No trusted connection for instance {name}"
        raise InventoryRefusedError(message)
    _require_literal_key(found.identity_file)
    values: dict[str, str | int] = {
        "instance_id": name,
        "instance_host": found.host,
        "instance_port": found.port,
        "instance_user": found.user,
        "instance_known_hosts_file": str(found.known_hosts),
        "instance_ssh_args": shlex.join(found.options),
    }
    if any(mark in str(value) for value in values.values() for mark in _TEMPLATED):
        message = f"Refusing template syntax in the connection of instance {name}"
        raise InventoryRefusedError(message)
    return values
