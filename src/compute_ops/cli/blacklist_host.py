#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist_run; tests supply their own Host.
"""Name what the blacklist commands borrow, and how they report refusals."""

import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

import click

from compute_ops.cli.damaged_record_text import database_failure
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.core.clock import utc_microseconds
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.state_root import real_root
from compute_ops.types import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class Host:
    """The environment and clock the commands borrow from the machine."""

    env: Mapping[str, str]
    clock: Callable[[], int]


def live_host() -> Host:
    """Use this process's environment and the wall clock."""
    return Host(os.environ, utc_microseconds)


@contextmanager
def reported() -> Iterator[None]:
    """Report a wrong provider as usage and every other refusal as exit 1."""
    with refusals(frozenset({"--provider"})):
        try:
            yield
        except StateError as error:
            raise click.ClickException(line_safe(error)) from None
        except sqlite3.Error as error:
            raise click.ClickException(database_failure(error)) from None


def state_root(host: Host, config_file: Path | None) -> Path:
    """Read only state_dir and return where it really leads."""
    path = config_path(host.env, selected=config_file)
    configured = local_state_dir(load_inputs(path, {}))
    try:
        return real_root(configured)
    except ValueError:
        message = (
            f"Cannot use state directory {line_safe(configured)}: "
            "it holds a character which no path can have"
        )
        raise click.ClickException(message) from None
