#!/usr/bin/env python3
# Fetch the intended instance and its endpoint through the proven client.
"""Read an instance's current endpoint fresh, for the account that is proven now.

Nothing here accepts a provider record from a caller: the instance is fetched
by its own number with the same client that proved the account, and the
answer must name that very instance at a literal host and port.
"""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.core.instance_names import qualified
from compute_ops.core.native_ids import native_number
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.instance_target import target_for_record
from compute_ops.providers.vast.provider_endpoint import reported_endpoint
from compute_ops.providers.vast.vast_instances import get_instance
from compute_ops.providers.vast.vast_payloads import whole_number_under

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def exact_record(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount
) -> Record:
    """Return the record the proven account lists for exactly this instance."""
    if instance.provider != proof.provider:
        message = "The instance belongs to another provider than the account"
        raise UnverifiedPinError(message)
    vast_id = native_number(instance.native_id)
    record = get_instance(client, vast_id)
    if record is None:
        raise InstanceAbsentError(vast_id)
    description = f"verifying instance {qualified(instance)}"
    if whole_number_under(record, "id", description) != vast_id:
        message = "The provider answered for a different instance"
        raise UnverifiedPinError(message)
    return record


def literal_target(path: Path, instance: ResourceId, record: Record) -> SshTarget:
    """Return the record's endpoint only if it can be used as it is.

    Host and port must be exact literals, and a login user the record names
    must be usable.
    """
    target = target_for_record(path, instance, record)
    checked_host(target.host)
    checked_port(target.port)
    return target


def fresh_target(
    client: VastClient,
    private_key_path: Path,
    instance: ResourceId,
    proof: VerifiedAccount,
) -> SshTarget:
    """Return where the instance is reached now, or refuse.

    Refused: an instance of another provider than the proven account's, one
    the account no longer lists, a record naming a different instance, a host
    or port that is not one unambiguous literal endpoint, and a named login
    user that is not usable.
    """
    record = exact_record(client, instance, proof)
    return literal_target(private_key_path, instance, record)


def fresh_endpoint(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount
) -> tuple[str, int]:
    """Return the host and port the provider reports for the instance now.

    The refusals of ``fresh_target``, except that the login user is not judged,
    because nothing logs in here. The record is judged by ``reported_endpoint``,
    and no private key is involved.
    """
    if instance.provider != proof.provider:
        message = "The instance belongs to another provider than the account"
        raise UnverifiedPinError(message)
    vast_id = native_number(instance.native_id)
    record = get_instance(client, vast_id)
    if record is None:
        raise InstanceAbsentError(vast_id)
    endpoint = reported_endpoint(record, vast_id)
    if endpoint is None:
        message = "The provider record is not an exact one for this instance"
        raise UnverifiedPinError(message)
    return endpoint
