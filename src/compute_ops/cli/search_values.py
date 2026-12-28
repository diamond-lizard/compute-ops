#!/usr/bin/env python3
# Imported by compute_ops.cli.search while Click parses the command line.
"""Parse search arguments with Click and the standard library only."""

from typing import TYPE_CHECKING, TypedDict

import click

if TYPE_CHECKING:
    from pathlib import Path


class SearchValues(TypedDict):
    """The parsed arguments of one search invocation."""

    provider: str
    gpu_count: int | None
    min_gpu_ram_gb: float | None
    disk_gb: int | None
    gpu_model: str | None
    new_volume_gb: int | None
    volume: tuple[str, str] | None
    filters: tuple[str, ...]
    volume_offers: bool
    as_json: bool
    show_blacklisted: bool
    config_file: Path | None


class QualifiedId(click.ParamType[tuple[str, str]]):
    """A resource ID written as provider and native ID around the first colon."""

    name = "provider:id"

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> tuple[str, str]:
        """Return both nonempty parts without altering either of them."""
        provider, _, native = value.partition(":")
        if not provider or not native:
            self.fail("expected <provider>:<id>", param, ctx)
        return provider, native
