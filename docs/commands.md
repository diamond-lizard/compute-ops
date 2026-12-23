# Commands

See the [README](../README.md) for what the project is, [setup](setup.md) for installation and configuration, and [state and recovery](state-and-recovery.md) for backups, restore and storage.

## Read this first

The command line cannot yet verify who owns a Vast account. A user ID read with an API key is not proof. Until that is supported:

| Command | What happens today |
| --- | --- |
| `rent-instance` | **Refused.** Instance creation on Vast has not been verified, so renting is off here and in the library. |
| `destroy-instance`, `destroy-volume`, `forget`, `adopt`, `record-host-key` | **Refused. They do not work from the command line.** |
| `status`, `reconcile` | List and compare no Vast resources. With existing usable state the report is incomplete (typically exit 3). With no state they exit 1 and print no report. |
| `setup-check` | Runs, but the account owner check fails (exit 1). |
| `restore-state` | Can install some backups, but cannot complete the recovery that follows. |
| `init-config`, `search`, `backup-state`, `migrate-state` | Do not need the owner to be verified. |

**Do not rely on this tool to see or stop spending.** Check and remove running instances and volumes in the Vast console.

Descriptions below of what a refused command does explain its design, not something you can do today.

## Running

Use `compute-ops COMMAND`, or `bin/compute-ops COMMAND` from a checkout. `compute-ops --help` and `compute-ops COMMAND --help` need no configuration.

Every command takes `--config-file PATH`. `init-config` creates that file, by default at the standard XDG configuration location, never overwrites it and prints its path. See [setup](setup.md). The other commands need the file. The state directory comes only from its `state_dir` key; no flag overrides it.

## The fourteen commands

| Command | Arguments and flags | Success means | Exit codes |
| --- | --- | --- | --- |
| `init-config` | `--config-file` | A new private configuration file exists; its path is printed | 0, 1, 2 |
| `search` | `--provider` (required), `--gpu-count`, `--min-gpu-ram-gb`, `--disk-gb`, `--gpu-model`, `--volume`, `--volume-offers`, `--new-volume-gb`, `--filter`, `--json` | Offers were listed, or none matched. Nothing is rented or reserved | 0, 1, 2 |
| `setup-check` | none | Every check passed (not possible today) | 0, 1, 2 |
| `status` | `--all`, `--charges`, `--json` | The report is complete, even if it lists issues | 0, 1, 2, 3 |
| `reconcile` | `--json` | No differences were found | 0, 1, 2, 3, 4 |
| `backup-state` | `--to PATH` | A verified backup was created; its path is printed | 0, 1, 2 |
| `migrate-state` | none | The state was upgraded, was already current, or does not exist | 0, 1, 2 |
| `restore-state` | exactly one of `--from PATH`, `--resume` | Recovery is complete | 0, 1, 2, 5 |
| `rent-instance` | `QUOTE`, `--gpu-count`, `--min-gpu-ram-gb`, `--disk-gb`, `--image`, `--volume`, `--create-volume`, `--new-volume-gb`, `--volume-offer`, `--mount-path`, `--yes` | The instance is ready (refused today) | 0, 1, 2 |
| `destroy-instance` | `ID`, `--yes` | The instance was destroyed; volumes are kept (refused today) | 0, 1, 2 |
| `destroy-volume` | `ID`, `--yes` | The volume and its data were destroyed (refused today) | 0, 1, 2 |
| `forget` | exactly one of `--instance ID`, `--volume ID`, `--attempt ATTEMPT` | A local record was discarded; nothing was destroyed (refused today) | 0, 1, 2 |
| `adopt` | exactly one of `--instance ID`, `--volume ID` | An existing tool-labelled resource was recorded (refused today) | 0, 1, 2 |
| `record-host-key` | `ID` | An independently verified SSH host key was pinned (refused today) | 0, 1, 2 |

`ID` and `QUOTE` have the form `vast:<number>`. `ATTEMPT` is 32 hexadecimal characters.

## Exit codes and output

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Refused, declined, failed or interrupted |
| 2 | Invalid usage |
| 3 | `status`, `reconcile`: an inventory, or requested billing, is incomplete |
| 4 | `reconcile`: differences found. An incomplete inventory (3) takes precedence |
| 5 | `restore-state`: recovery is still active |

For commands that can change things, exit 1 does not prove that nothing changed. Read the message.

`status` and `reconcile` need existing state. With none at `state_dir` they exit 1 and print no report.

Results go to standard output. Errors, warnings and questions go to standard error. `setup-check` prints all its check lines to standard output, including failed ones. With `--json`, `status`, `reconcile` and `search` print JSON. `restore-state` prints its outcome to standard output for exit 0 and 5, otherwise to standard error. Ctrl-C exits 1 without a traceback; `rent-instance` and the destroy commands also say what may still exist.

## Consent

A yes-or-no question is agreed to by typing `yes` or `y`. Anything else declines. Without a terminal the command line treats the question as unanswered. Some questions ask for something else, such as a fingerprint, or the word `retry` or `quit`; follow the prompt.

- `init-config`, `search`, `setup-check`, `status`, `reconcile` and `backup-state` ask nothing.
- `forget`, `adopt`, `record-host-key`, `migrate-state` and `restore-state` accept only a terminal answer. They have no `--yes`.
- `destroy-instance` and `destroy-volume` show what would be lost. `--yes` confirms in advance, except while a restoration recovery is pending.
- `rent-instance --yes` consents to the rental only. It never acknowledges outstanding charges, chooses to retry an unresolved creation, or answers the question that creates local state.

## Locks

One process at a time may change a state directory. A command that finds it busy normally stops at once; wait for the other command and retry. The exception is releasing an unresolved creation after you have answered the question for it, in `forget --attempt` or during `rent-instance`: that waits up to `lock_wait_seconds`. Both commands are refused today. Do not delete files in the state directory to clear a busy message.

A `Cannot guard` or `Cannot lock` message does not necessarily mean another command is running. It can also mean a problem with access to the state directory or with its contents.

Use one state directory for one account. Separate directories share no lock, records or pinned keys.

## Money

- Provider resources bill according to the provider's terms whether or not this tool knows about them.
- Destroying an instance does not destroy a volume.
- `forget` removes local records only. A forgotten creation request may still succeed later and bill.
- `restore-state` and `backup-state` change nothing at the provider.
- A search result reserves nothing, and its price may differ later.
- A rental spends money. A failed or interrupted one can leave resources running.

## What reports can and cannot tell you

- An incomplete inventory does not show that a resource is absent.
- Billed charges are read only with `status --charges`, over the last `charges_lookback_days` days. Their coverage is never claimed to be complete.
- A missing amount is unknown, not zero.
- Estimates use the accepted terms and projections describe future spend. Neither is a charge. A total can be partial.

## Examples that rent nothing

These do not rent, destroy or change anything at the provider. `search` and `setup-check` read your API key from `pass` and contact the provider. `status` and `reconcile` also read the key, but because the account owner cannot be verified they refuse to list resources without contacting the provider.

```sh
compute-ops --help
compute-ops search --provider vast --gpu-count 1 --min-gpu-ram-gb 24 --disk-gb 64
compute-ops search --provider vast --gpu-count 1 --min-gpu-ram-gb 24 --disk-gb 64 --filter vast.verified=true --filter vast.region=DE --json
compute-ops search --provider vast --volume-offers --new-volume-gb 100
compute-ops setup-check
compute-ops status
compute-ops reconcile --json
```

Search filters are `vast.machine_id=N` (both modes), `vast.verified=true|false`, `vast.min_reliability=0..1` and `vast.region=CODE` (instances only).

## Safe troubleshooting

1. Run `compute-ops setup-check` and read every line. The owner check is expected to fail; the others are still meaningful.
2. Run `compute-ops status`. With existing usable state, expect an incomplete report (typically exit 3) while the owner cannot be verified. With no state, it exits 1 and prints no report.
3. Look at running resources and charges in the Vast console.
4. Keep the state directory as it is. Do not edit or delete files in it.
