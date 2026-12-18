#!/usr/bin/env python3
# Fetch the intended instance and its endpoint through the proven client.
"""Read an instance's current endpoint fresh, for the account that is proven now.

Nothing here accepts a provider record from a caller: the instance is fetched
by its own number with the same client that proved the account, and the
answer must name that very instance at a literal host and port.
"""

from typing import TYPE_CHECKING

from vast_engine.endpoint_syntax import checked_host, checked_port
from vast_engine.instance_names import qualified
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.instance_target import target_for_record
from vast_engine.native_ids import native_number
from vast_engine.provider_endpoint import reported_endpoint
from vast_engine.unverified_pin import UnverifiedPinError
from vast_engine.vast_instances import get_instance
from vast_engine.vast_payloads import whole_number_under

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.identity import ResourceId
    from vast_engine.ssh_target import SshTarget
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.vast_client import VastClient


def fresh_target(
    client: VastClient,
    private_key_path: Path,
    instance: ResourceId,
    proof: VerifiedAccount,
) -> SshTarget:
    """Return where the instance is reached now, or refuse.

    Refused: an instance of another provider than the proven account's, one
    the account no longer lists, a record naming a different instance, and a
    host or port that is not one unambiguous literal endpoint.
    """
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
    target = target_for_record(private_key_path, instance, record)
    checked_host(target.host)
    checked_port(target.port)
    return target


def fresh_endpoint(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount
) -> tuple[str, int]:
    """Return the host and port the provider reports for the instance now.

    The same refusals as ``fresh_target``, with the record judged by
    ``reported_endpoint``; no private key is involved.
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
