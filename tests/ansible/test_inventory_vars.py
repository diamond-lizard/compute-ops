#!/usr/bin/env python3
# Check what a trusted connection hands to Ansible, using a real recorded pin.
"""The strict options must arrive with every argument boundary intact."""

import os
import shlex
from pathlib import Path

from checked_support import kept_pin
from inventory_support import report_on
from pin_support import slot_file

from compute_ops.ansible import extra_vars


def test_the_strict_options_reach_ansible_with_their_boundaries(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=False)
    key = Path("/operator keys/id for rented machines")
    found = extra_vars(report_on(held, key), held.identity)
    args = shlex.split(str(found.pop("instance_ssh_args")))
    known_hosts = str(slot_file(held.bound.root))
    assert found == {
        "instance_id": "vast:9",
        "instance_host": "proxy",
        "instance_port": 100,
        "instance_user": "root",
        "instance_known_hosts_file": known_hosts,
    }
    assert args[:4] == ["-F", os.devnull, "-i", str(key)]
    assert args.count("-i") == 1
    assert "StrictHostKeyChecking=yes" in args
    assert f"UserKnownHostsFile={known_hosts}" in args
    assert "Port=100" in args
