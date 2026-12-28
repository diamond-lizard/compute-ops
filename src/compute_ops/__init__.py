"""Provision and track rented GPU instances and persistent volumes.

The supported library is exactly the names listed in ``__all__`` of these
modules:

- ``compute_ops``: provider-qualified identities, account proof and consent;
- ``compute_ops.api``: opening a provider session;
- ``compute_ops.lifecycle``: rent, destroy, adopt, settle, forget and pin;
- ``compute_ops.maintenance``: create, back up, restore and resume state, and
  keep the machine blacklist;
- ``compute_ops.reports``: setup checks, searches and the account report;
- ``compute_ops.types``: resource targets and exceptions;
- ``compute_ops.api_inputs``, ``compute_ops.api_outcomes`` and
  ``compute_ops.api_interaction``: request, result and interaction types;
- ``compute_ops.ansible``: inventory variables, packaged Ansible files and a
  playbook runner, which needs the ``ansible`` extra.

Everything else is private, including ``compute_ops.core``,
``compute_ops.providers``, the remaining modules and any attribute not listed,
and may change without notice. Database, lock, publication, wire and transport
objects are never part of the library.

Only Vast is configured, and recorded state is bound to the account it was
created with. Provider-neutral types do not mean another provider can be
plugged in. Native IDs and quote handles are opaque strings.

Versions follow semantic versioning while the API is at 0.x: a new minor
version may break callers, a patch release does not. Pin a minor version. The
API stays at 0.x until a second provider has exercised it.
"""

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY, ToolIdentity
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.verified_account import VerifiedAccount

__all__ = [
    "DEFAULT_TOOL_IDENTITY",
    "Confirmation",
    "ConfirmationRequiredError",
    "ResourceId",
    "ResourceKind",
    "ToolIdentity",
    "VerifiedAccount",
]
