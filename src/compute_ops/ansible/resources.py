#!/usr/bin/env python3
# Locate the packaged bridge playbook, configuration and roles.
# Usage: with ansible_resources() as resources: ...
"""Filesystem paths to the packaged Ansible content."""

from contextlib import contextmanager
from dataclasses import dataclass
from importlib.resources import as_file, files
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class AnsibleResources:
    """Paths to packaged content, valid only inside ``ansible_resources``."""

    config: Path
    add_host: Path
    roles: Path


def check_complete(resources: AnsibleResources) -> None:
    """Raise FileNotFoundError unless every packaged path exists.

    Without its configuration Ansible would fall back to the caller's own.
    """
    for path, present in (
        (resources.config, resources.config.is_file()),
        (resources.add_host, resources.add_host.is_file()),
        (resources.roles, resources.roles.is_dir()),
    ):
        if not present:
            message = f"packaged Ansible content is missing: {path.name}"
            raise FileNotFoundError(message)


@contextmanager
def ansible_resources() -> Iterator[AnsibleResources]:
    """Yield the packaged paths, removing any temporary copy on exit.

    Raises:
        FileNotFoundError: the installed content is incomplete.

    """
    with as_file(files("compute_ops.ansible") / "data") as data:
        resources = AnsibleResources(
            config=data / "ansible.cfg",
            add_host=data / "add_host.yml",
            roles=data / "roles",
        )
        check_complete(resources)
        yield resources
