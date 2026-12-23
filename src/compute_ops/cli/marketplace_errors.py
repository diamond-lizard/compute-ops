#!/usr/bin/env python3
# Wrap a provider-backed command's work in `with refusals(supplied_flags):`.
"""Turn library refusals into Click errors with the documented exit codes."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

import click

from compute_ops.config.effective_values import EffectiveSettingError
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.credential_errors import CredentialError
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.search_filters import SearchFilterError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from collections.abc import Set as AbstractSet


@contextmanager
def refusals(supplied: AbstractSet[str]) -> Iterator[None]:
    """Report a rejected flag as usage (exit 2) and other failures as exit 1.

    ``supplied`` names the flags given on the command line, so that a bad or
    missing config value is never reported as a command-line mistake.
    """
    try:
        yield
    except SearchFilterError as error:
        raise click.UsageError(str(error)) from None
    except EffectiveSettingError as error:
        if error.option in supplied:
            raise click.UsageError(str(error)) from None
        raise click.ClickException(str(error)) from None
    except ProviderCallError as error:
        message = f"{error}: {error.failure.cause.value}"
        raise click.ClickException(message) from None
    except (ConfigError, CredentialError, OSError) as error:
        raise click.ClickException(str(error)) from None
