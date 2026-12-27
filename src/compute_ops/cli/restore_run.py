#!/usr/bin/env python3
# Imported by compute_ops.cli.restore once the command line has been parsed.
"""Resolve inputs, run one restoration or resume and report its outcome."""

import sqlite3
from contextlib import contextmanager
from typing import TYPE_CHECKING

import click

from compute_ops.api_interaction import RestoreAnswers
from compute_ops.api_outcomes import restore_exit
from compute_ops.cli.restore_access import opened_access
from compute_ops.cli.restore_assembly import install, resume
from compute_ops.cli.restore_consent import InstallAnswers, TerminalAnswers
from compute_ops.cli.restore_host import live_host
from compute_ops.cli.restore_recovery_text import recovery_lines
from compute_ops.cli.restore_result_text import result_lines
from compute_ops.cli.restore_settings import restore_settings
from compute_ops.cli.shown_storage import ShownStorage
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.types import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.cli.restore_access import Access
    from compute_ops.cli.restore_host import RestoreHost

_REPORTED = (0, 5)


@contextmanager
def _refusals() -> Iterator[None]:
    """Report configuration, state and storage refusals as exit 1."""
    try:
        yield
    except (ConfigError, StateError, OSError) as error:
        raise click.ClickException(line_safe(error)) from None
    except sqlite3.Error as error:
        message = f"State database operation failed: {line_safe(error)}"
        raise click.ClickException(message) from None


def _emit(lines: list[str], code: int, answers: TerminalAnswers) -> int:
    if answers.unasked:
        note = "Standard input is not a terminal, so nothing could be confirmed."
        lines = [*lines, note]
    click.echo("\n".join(map(line_safe, lines)), err=code not in _REPORTED)
    return code


def _from(
    host: RestoreHost,
    access: Access,
    source: Path,
    config_file: Path | None,
    configured: Path,
) -> int:
    fs = native_filesystem()
    storage = ShownStorage.find(configured=configured, root=access.local.root, fs=fs)
    answers = InstallAnswers(host.confirmation, storage=storage)
    asked = RestoreAnswers(answers, answers, host.pins)
    found = install(access, source, storage, asked, config_file)
    return _emit(result_lines(found), restore_exit(found), answers)


def _resume(host: RestoreHost, access: Access, config_file: Path | None) -> int:
    answers = TerminalAnswers(host.confirmation)
    found = resume(access, answers, config_file)
    return _emit(recovery_lines(found), found.exit_status, answers)


def _dispatch(host: RestoreHost, source: Path | None, config_file: Path | None) -> int:
    resuming = source is None
    local, reads, configured = restore_settings(host, config_file, resuming=resuming)
    with opened_access(host, reads, local) as access:
        if source is None:
            return _resume(host, access, config_file)
        return _from(host, access, source, config_file, configured)


def run_restore(
    make_host: Callable[[], RestoreHost] | None,
    source: Path | None,
    config_file: Path | None,
) -> int:
    """Restore from ``source``, or resume when it is None; return the exit code."""
    with _refusals():
        return _dispatch((make_host or live_host)(), source, config_file)
