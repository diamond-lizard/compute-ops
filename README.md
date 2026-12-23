# compute-ops

A command-line tool and Python library for renting, tracking and tearing down
GPU instances and persistent volumes. It is designed to keep local records,
reconcile them with the provider account, report costs and pin SSH host keys.
Requires Python 3.14.10 or newer. Only Vast is configured.

## Current limits: read this first

**This is not ready for operational use with paid resources.** Behaviour
described here has been checked offline, against simulated provider responses.
Paths that lack the evidence they need are gated and refuse.

The installed command has no way to verify who owns a Vast account's inventory.
It refuses, or reports incomplete results, where that proof is needed.

| Command | Current behaviour |
| --- | --- |
| `init-config` | Creates a configuration file |
| `search` | Reads marketplace offers with your API key |
| `setup-check` | Runs, but exits 1 because the account owner check fails |
| `status`, `reconcile` | Need existing readable state; without it they exit 1 and make no report. With it they normally exit 3: account resources are not listed |
| `rent-instance` | Gated: refused because instance creation on Vast is not verified |
| `destroy-instance`, `destroy-volume`, `forget`, `adopt`, `record-host-key` | Gated: refused without owner proof |
| `backup-state` | Local only; needs existing state |
| `migrate-state` | Local only; with no state it exits 0 and creates nothing |
| `restore-state` | Can install a compatible backup; recovery then stays pending |

The command cannot create new state by renting or adopting: renting is refused,
and adopting needs the proof.

`restore-state --from` needs no live proof for a backup of the same account as
the current state, subject to its other checks and your confirmation at a
terminal. A backup of a different account is refused. **With no current state,
the backup's account is not checked.** Confirm yourself that the backup comes
from a trusted source and belongs to the account you intend. A refusal before
installation exits 1. Once installed, recovery remains pending (exit 5).

**Do not rely on this command to find or stop charges.** Use the provider's
console to see what exists and to delete it. An incomplete or empty report does
not show that nothing is billing.

Other limits:

- Vast volume creation and attachment are gated. The current adapter cannot
  establish the size and attachment evidence a volume rental needs, and refuses
  it. Searching volume offers is available.
- Renting is refused from the library too: `rent` raises `SelectionError`. An
  account proof does not enable it, and no setting does.
- The library accepts an account proof that you supply (see below). That does
  not establish that rental, destruction or recovery behaves correctly against
  the live Vast service.
- Managed state is supported on Linux only.

## Money and risk

- Provisioned instances and volumes can continue to accrue charges until their
  deletion is confirmed. What is charged depends on the provider and on the
  resource's state.
- Destroying an instance does not destroy a volume.
- The tool sets no spending limit and no maximum rental duration.
- Search results are quotes. They reserve nothing and prices can change.
- A failed or interrupted operation may leave something billing. Check the
  provider's console before trying a paid operation again.
- Billed charges are read only when a report asks for them, and their coverage
  is never claimed complete. Missing is not zero.

## Getting started

From a checkout:

```sh
uv sync
uv run compute-ops --help
uv run compute-ops init-config
```

## Documentation

- [Setup](docs/setup.md): installation, configuration, credentials,
  permissions, Ansible and library use.
- [Commands](docs/commands.md): options and command outcomes.
- [State and recovery](docs/state-and-recovery.md): local state, backups and
  restoration.

## Supported library

The supported names are those in `__all__` of these modules. Everything else,
including `compute_ops.core` and `compute_ops.providers`, is private.

| Module | Contents |
| --- | --- |
| `compute_ops` | Qualified resource IDs, account proof, consent, tool identity |
| `compute_ops.api` | Opening a session |
| `compute_ops.lifecycle` | `rent`, `destroy`, `adopt`, `settle_attempt`, `forget`, `record_host_key` |
| `compute_ops.maintenance` | `bind_state`, `migrate_state`, `backup_state`, `restore_state`, `resume_recovery` |
| `compute_ops.reports` | `check_setup`, searches, `build_report`, `render_report` |
| `compute_ops.types` | Resource targets and exceptions |
| `compute_ops.api_inputs` | Requests and injected tools |
| `compute_ops.api_outcomes` | Results |
| `compute_ops.api_interaction` | Askers, prompts, streams and waiting |
| `compute_ops.ansible` | Inventory variables, packaged Ansible files, playbook runner (running playbooks needs the `ansible` extra) |

```python
from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.reports import InstanceQuery, Requirement, search_instances

local = LocalState(state_root, utc_microseconds)
retry = RetryConfig(
    initial_backoff_seconds=1, max_backoff_seconds=30, max_attempts=5
)
need = Requirement(gpu_count=1, vram_per_gpu_gb=24, disk_gb=64)
with open_vast_session(api_key, prove_owner, local, retry) as session:
    quotes = search_instances(session, InstanceQuery(need))
```

`state_root`, `utc_microseconds`, `api_key` and `prove_owner` are yours to
provide. Searching does not ask for the account proof.

## What you supply

- `prove_owner(api_key)` returns a `VerifiedAccount` for the owner of that
  account's inventory, or `None`. The library has no way to establish this
  itself. A user ID read with the key is not proof of ownership. Operations
  that depend on the account refuse without proof. A wrong proof defeats the
  protection that ties state to one account.
- `DurableStorage(ancestor)`, for creating or restoring state, names an existing
  directory above the state area that you have already made durable on a local
  disk. The library checks that it stays in place, not that it is durable.

`check_setup` takes no proof, so its account owner check fails.

## Consent

Operations that change state take the writer lock themselves. `adopt`,
`settle_attempt` and `record_host_key` need an interactive answer. `rent`,
`destroy` and `forget` also accept consent given in advance, except `destroy`
and `forget` while a restoration recovery is pending. Acknowledging outstanding
charges and choosing retry or quit are separate questions. `restore_state` asks
through the answers you pass it. `backup_state` does not ask. Prompts and
notices default to the terminal and standard error.

## Migration

`migrate_state(root, confirm, reader)` works on local state only. It previews an
upgrade, asks, and takes a verified backup first. This release has no upgrade
step: it reports absent or current state and refuses any other schema version,
changing nothing.

## Versioning

Semantic versioning, at 0.x: a new minor version may break callers and a patch
release does not. Pin a minor version. The API stays at 0.x until a second
provider has exercised it. Provider-neutral types do not make another provider
pluggable.
