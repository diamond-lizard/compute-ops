#!/usr/bin/env python3
# Imported by provider-backed commands after Click has parsed their arguments.
"""Supply a command's environment, settings file and provider read services."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.providers.vast.credentials import read_api_key
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from compute_ops.config.effective_values import Inputs


@dataclass(frozen=True, slots=True)
class Host:
    """What a command borrows from the machine it runs on."""

    env: Mapping[str, str]
    services: SetupServices


def live_host() -> Host:
    """Use this process's environment, ``pass`` and an HTTPS transport."""
    return Host(os.environ, SetupServices(read_api_key, open_transport))


def read_inputs(
    host: Host, config_file: Path | None, overrides: Mapping[str, object]
) -> Inputs:
    """Read the selected settings file once, with the supplied flag values."""
    return load_inputs(config_path(host.env, selected=config_file), overrides)
