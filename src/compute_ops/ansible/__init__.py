#!/usr/bin/env python3
# Public names of the optional Ansible integration.
# Usage: from compute_ops.ansible import extra_vars, run_playbook
"""Run trusted playbooks against rented instances.

Importing this package does not import Ansible. Running a playbook needs the
``ansible`` extra. Nothing else in the library runs a playbook.
"""

from compute_ops.ansible.inventory import InventoryRefusedError, extra_vars
from compute_ops.ansible.playbook_run import AnsibleMissingError, run_playbook
from compute_ops.ansible.resources import AnsibleResources, ansible_resources

__all__ = [
    "AnsibleMissingError",
    "AnsibleResources",
    "InventoryRefusedError",
    "ansible_resources",
    "extra_vars",
    "run_playbook",
]
