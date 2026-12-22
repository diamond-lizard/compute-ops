# Ansible content

Provider-neutral connection and package setup for rented instances. Install the
`ansible` extra (`compute-ops[ansible]`) to run playbooks.

Nothing here runs automatically. Renting, restoring and every other library
operation run no playbook.

## Running a playbook

```python
from pathlib import Path

from compute_ops.ansible import extra_vars, run_playbook

status = run_playbook(Path("site.yml"), extra_vars(report, instance))
```
Build the report with `connections=` so it includes recorded SSH connection
details. `extra_vars(report, instance)` supplies the variables the bridge
needs and raises `InventoryRefusedError` if the report has no trusted
connection for that instance.
raises `InventoryRefusedError` when the instance cannot safely be connected to.

`run_playbook` keeps your working directory and streams, and returns the exit
status of Ansible unchanged. Without the extra it raises `AnsibleMissingError`.

A playbook runs with your privileges and can override the connection settings
of the bridge. Run only playbooks you trust.

The playbook uses the packaged configuration. `ANSIBLE_*` and `_ANSIBLE_*`
environment variables are not passed on, and the Ansible interpreter ignores
`PYTHON*` variables. Extra variables named `ansible_*` or
`compute_ops_add_host` are refused. Extra variables are passed on the command
line, where other local users may see them, so put no secrets in them.

## Connecting to the instance

Import the bridge first. It adds the instance to the in-memory inventory:

```yaml
- name: Add the rented instance
  ansible.builtin.import_playbook: "{{ compute_ops_add_host }}"
```

Later plays target the added host by name, or the `rented` group.

The known-hosts path is opaque, absolute and in OpenSSH format: never build,
search for or modify it, and do not rely on its directory or file name. The
bridge refuses to add an instance whose file is missing or empty.

## Using the files directly

```python
from compute_ops.ansible import ansible_resources

with ansible_resources() as resources:
    ...  # resources.config, resources.add_host, resources.roles
```

These paths are valid only inside the `with` block, which must outlive any
process that uses them.

## System packages role

`system_packages` expects a root connection and installs the packages in
`system_packages_list` with the target's system package manager. Optionally,
`system_packages_python_packages` installs Python packages system-wide with
`uv`. The target image must already provide `uv`; there is no fallback
installer. The Python package task does not run in check mode.

Set `system_packages_shell_block_lines` to manage a shell configuration block.
The default path is `/root/.bashrc`; override it with
`system_packages_shell_path`. Set `system_packages_shell_marker` to identify
this caller's block. The marker must contain `{mark}` and defaults to
`# {mark} managed shell setup`. Keep the marker stable across runs to update
the same block.

Use the bridge and role only after SSH readiness and, if applicable, mount
verification succeed.
