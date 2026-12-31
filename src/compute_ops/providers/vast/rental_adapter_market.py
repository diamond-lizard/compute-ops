#!/usr/bin/env python3
# Read the one exact named Vast quote and bind a rental's selection ports.
"""Reads only; the quote is rechecked by exact identity, never substituted."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.rental_selection_ports import SelectionPorts, VolumePorts
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.providers.vast.instance_quote_search import named_instance_quote
from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.rental_adapter_requests import whole
from compute_ops.providers.vast.rental_adapter_runtime import PROVIDER
from compute_ops.providers.vast.rental_adapter_volumes import READ, Volumes
from compute_ops.providers.vast.volume_attachments import new_volume_provable
from compute_ops.providers.vast.volume_inventory import get_attached_volume_info

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_quotes import Quote
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Market:
    """The borrowed client's instance quote read; nothing here sends."""

    client: VastClient

    def get_quote(self, handle: str, need: Requirement) -> Quote:
        """Return the one exact named instance quote, or refuse it."""
        try:
            return named_instance_quote(self.client, whole(handle, "offer"), need)
        except OfferGoneError:
            refuse(Refusal.QUOTE, "the named offer is no longer on the market")
        except READ:
            refuse(Refusal.QUOTE, "the named offer could not be read exactly")

    def selection(self, run: Runtime, read_key: Callable[[], str]) -> SelectionPorts:
        """Bind the account, quote, key and volume reads of one selection."""
        volumes = Volumes(self.client)
        ports = VolumePorts(
            partial(get_attached_volume_info, self.client),
            volumes.quote,
            volumes.fits,
            volumes.level,
            partial(new_volume_provable, self.client),
            rents_existing=False,  # renting with an existing volume is refused
        )
        return SelectionPorts(
            name=PROVIDER,
            supports_volumes=True,
            check_access=run.check_access,
            get_quote=self.get_quote,
            list_ssh_keys=run.list_ssh_keys,
            read_key=read_key,
            volumes=ports,
        )
