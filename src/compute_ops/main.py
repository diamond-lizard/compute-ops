#!/usr/bin/env python3
# The one command group behind the installed script and `python -m compute_ops`.
"""Name each command in a table and import it only when it is dispatched."""

import click

_PROGRAM_VARIABLE = "COMPUTE_OPS_PROGRAM_NAME"
_COMMANDS = {
    "init-config": (
        "compute_ops.cli.init_config:init_config",
        "Create a new configuration file.",
    ),
    "search": (
        "compute_ops.cli.search:search",
        "Search instance quotes or volume offers.",
    ),
    "backup-state": (
        "compute_ops.cli.local_maintenance:backup_state",
        "Create a verified state backup.",
    ),
    "migrate-state": (
        "compute_ops.cli.local_maintenance:migrate_state",
        "Upgrade state after creating a verified backup.",
    ),
    "setup-check": (
        "compute_ops.cli.setup_check:setup_check",
        "Check configuration, credentials and provider access.",
    ),
    "status": ("compute_ops.cli.report:status", "Show resources and issues."),
    "reconcile": ("compute_ops.cli.report:reconcile", "Report state discrepancies."),
}


class RootGroup(click.Group):
    """A group that imports a subcommand on dispatch and stops quietly on Ctrl-C."""

    def __init__(self, commands: dict[str, tuple[str, str]]) -> None:
        """Register each ``name: ("module:attribute", summary)`` without importing."""
        super().__init__(
            help="Rent, track and tear down GPU instances and volumes.",
            commands=[
                click.Command(name, short_help=summary)
                for name, (_, summary) in commands.items()
            ],
        )
        self._targets = {name: target for name, (target, _) in commands.items()}

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        """Import the named command; leave an unknown name unknown."""
        target = self._targets.get(cmd_name)
        if target is None:
            return super().get_command(ctx, cmd_name)
        module, _, attribute = target.partition(":")
        loaded = __import__(module, fromlist=[attribute])
        command: click.Command = getattr(loaded, attribute)
        return command

    def format_commands(
        self, ctx: click.Context, formatter: click.HelpFormatter
    ) -> None:
        """List the registered summaries so that root help imports no command."""
        rows = [
            (name, self.commands[name].get_short_help_str(formatter.width))
            for name in self.list_commands(ctx)
        ]
        with formatter.section("Commands"):
            formatter.write_dl(rows)

    def invoke(self, ctx: click.Context) -> object:
        """Exit 1 on interruption, still printing notices attached to it."""
        try:
            return super().invoke(ctx)
        except KeyboardInterrupt as interrupted:
            _report_interrupt(interrupted)
            raise click.exceptions.Exit(1) from None


def _report_interrupt(interrupted: KeyboardInterrupt) -> None:
    """Keep operation-specific recovery notices without a generic abort."""
    for notice in getattr(interrupted, "__notes__", ()):
        click.echo(notice, err=True)


cli = RootGroup(_COMMANDS)


def main() -> None:
    """Run the root group under the name the operator invoked."""
    import os  # noqa: PLC0415

    cli.main(prog_name=os.environ.get(_PROGRAM_VARIABLE) or None)
