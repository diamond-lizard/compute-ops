#!/usr/bin/env python3
# Imported by the resource command declarations while Click parses them.
"""Refuse malformed, repeated or unsupported selectors before any input or I/O."""

import re
from pathlib import Path

import click

from compute_ops.cli.search_values import QualifiedId

_ATTEMPT = re.compile(r"[0-9a-fA-F]{32}")


class VastTarget(QualifiedId):
    """A qualified ID of the supported provider with a positive whole number."""

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> tuple[str, str]:
        """Return the provider and native ID, or fail as a usage error."""
        provider, native = super().convert(value, param, ctx)
        number = native.isascii() and native.isdigit() and not native.startswith("0")
        if provider != "vast" or not number:
            self.fail("expected vast:<positive number>", param, ctx)
        return provider, native


class AttemptId(click.ParamType[str]):
    """The 32 hexadecimal characters that name one local creation attempt."""

    name = "attempt-id"

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> str:
        """Return the ID unchanged, or fail as a usage error."""
        if not _ATTEMPT.fullmatch(value):
            self.fail(
                "expected a 32-character hexadecimal rental attempt ID", param, ctx
            )
        return value


def config_option() -> click.Option:
    """Declare the settings file override shared by these commands."""
    return click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, dir_okay=False),
        help="Use this configuration file.",
    )


def selected[T](given: dict[str, tuple[T, ...]]) -> tuple[str, T]:
    """Return the only selector given exactly once, or fail as a usage error."""
    found = [(name, value) for name, values in given.items() for value in values]
    if len(found) != 1:
        options = ", ".join(f"--{name}" for name in given)
        message = f"give exactly one of {options}, once"
        raise click.UsageError(message)
    return found[0]
