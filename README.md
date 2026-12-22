# compute-ops

A Python library that provisions, tracks and tears down rented GPU instances
and persistent volumes. Python 3.14.10 or newer. Only Vast is configured.

It is more than a provider SDK: creation survives crashes, state is reconciled
with the account, costs are reported, SSH host keys are pinned and volumes are
planned.

## Supported library

The supported names are those in `__all__` of these modules. Everything else,
including `compute_ops.core` and `compute_ops.providers`, is private.

| Module | Contents |
| --- | --- |
| `compute_ops` | Qualified resource IDs, account proof, consent |
| `compute_ops.api` | Opening a session |
| `compute_ops.lifecycle` | `rent`, `destroy`, `adopt`, `settle_attempt`, `forget`, `record_host_key` |
| `compute_ops.maintenance` | `bind_state`, `migrate_state`, `backup_state`, `restore_state`, `resume_recovery` |
| `compute_ops.reports` | `check_setup`, searches, `build_report`, `render_report` |
| `compute_ops.types` | Resource targets and exceptions |
| `compute_ops.api_inputs` | Requests and injected tools |
| `compute_ops.api_outcomes` | Results |
| `compute_ops.api_interaction` | Askers, prompts, streams and waiting |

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

## What you supply

- `prove_owner(api_key)` returns a `VerifiedAccount` for the owner of that
  account's inventory, or `None`. The library has no way to establish this
  itself. A user ID read with the key is not proof of ownership. Operations
  that depend on the account refuse without proof.
- `DurableStorage(ancestor)`, for creating or restoring state, names an existing
  directory above the state area that you have already made durable on a local
  disk. The library checks that it stays in place, not that it is durable.

## Consent

Operations that change state take the writer lock themselves. `adopt`,
`settle_attempt` and `record_host_key` need an interactive answer. `rent`,
`destroy` and `forget` also accept consent given in advance, except `destroy`
and `forget` while a restoration recovery is pending. Acknowledging outstanding
charges and choosing retry or quit are separate questions. `backup_state` does
not ask. Prompts and notices default to the terminal and standard error.

## Reports and limits

Billed charges are read only when a report asks for them, and their coverage is
never claimed complete; missing is not zero.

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
