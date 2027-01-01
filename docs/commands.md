# Commands

See the [README](../README.md) for what the project is, [setup](setup.md) for installation and configuration, and [state and recovery](state-and-recovery.md) for backups, restore and storage.

## Read this first

Commands that depend on your Vast account first check that the API key belongs to a personal account. Team keys are refused; they are recognised by the team ID Vast reports, so a key which Vast reports as having no team is treated as personal, and one whose record does not say is refused. Searching offers, and therefore `setup-check`, needs the `misc` permission. Vast documents `instance_write` for destroying instances and volumes, which has not been tested with a limited key. Read [the account check](../README.md#the-account-check) for the permissions the key needs and for what the check cannot detect.

| Command | What happens today |
| --- | --- |
| `rent-instance` | **Spends real money.** Rents an instance, with no volume, a new one or an existing one. |
| `destroy-instance`, `destroy-volume`, `record-host-key` | Work, with existing state. |
| `adopt`, `forget` | Work for instances and volumes and, for `forget`, rental attempts. For a volume, `adopt` shows the size bought as part of the accepted terms, then the size Vast lists now (or `unknown`), and warns with both sizes when they differ; a manual adoption has no accepted terms and no such warning. A volume record is forgotten only once the whole volume list omits the volume. An unresolved volume creation is released only on your answer, after its listed volumes are shown (see [state and recovery](state-and-recovery.md#unresolved-evidence)). |
| `status`, `reconcile` | List and compare instances and volumes. With no state they exit 1 and print no report. |
| `setup-check` | Checks, among other things, that the account can be proven and that the state directory can be used or created. |
| `restore-state` | Installs a backup and runs the recovery that follows. |
| `init-config`, `search`, `backup-state`, `migrate-state`, `blacklist` | Do not check the account, except `blacklist add` where there is no state yet. |

With `--create-volume` a new volume is bought first, on the offer's machine, and then the instance which mounts it. Before anything is bought, the rental is refused if Vast's instance list cannot be read completely or an instance on it does not plainly say which volumes it has, because the new volume could not be shown unused. The volume counts as this rental's only when the volume list shows the sent name on exactly one volume, on the machine asked for, and no other record holds its ID; if the create reply named an ID, it must be that volume. Otherwise nothing more is created, deleted or sent again: the attempt stays unresolved, the volume may exist and bill, and a later `rent-instance` looks for it again under the same conditions; if it finds it, that run records the volume and deletes it, without asking, as the cleanup of the unfinished rental. If Vast lists another size than you bought, a warning shows both. If it lists no usable size (none, or not a positive whole number), a warning gives the size you bought, and the size shows as unknown: `status` leaves it empty (`-` in Markdown, `null` in `--json`) and estimates no storage cost for the volume. Either way the rental continues, the volume is not deleted for it, and the listed size is not saved. A new volume is kept when you destroy the instance, and `--volume` attaches it again. None of this has been tried against the live service through this tool.

When a create of an instance or a volume is not a proven success, the command prints what Vast sent back on standard error, once the outcome is recorded (or recording it failed) and before any lookup wait: the HTTP status and the whole reply body, or, if no complete reply could be read, that fact with the type and text of the exception. The body is shown whole and is not filtered, shortened or redacted, except that bytes which are not valid UTF-8 are replaced and an empty body is shown as `(empty)`. This covers a refusal, a rate limit, a server error, a network failure or timeout, a reply that breaks off, a success reply whose `success` is not true, and a success reply that names no valid ID (no `new_contract` for an instance, no `volume_name` of the form `V.<id>` for a volume). Because nothing is removed, **it may contain secrets**, such as an instance API key: do not paste it into a public place. It is only printed; it is saved in no state file, report or log, and it does not change how the outcome is judged, retried or reported. A Ctrl-C while it is printed leaves the recorded outcome as it was.

With `--volume ID` the rental attaches a volume you already have. It needs an offer on that volume's machine (`search --volume ID` lists them), and the volume must be free: a volume which either of Vast's lists shows in use, or does not show reliably, is refused. It is checked again before the instance is created. Before consent the terms show the size Vast lists now (`not published` if it cannot be read), the volume's status as Vast reports it, that it already bills for storage which the prices shown do not include, and, only where the purchase is recorded here, the rates accepted then. A saved rate which is damaged is shown as `unknown (the saved price is damaged)`, and the rental goes ahead. If the volume lists any instance but the new one while the mount is being verified, the rental fails: the new instance is destroyed under the usual cleanup rules, and the volume and the other instance are not touched. This is checked at startup only. The volume keeps billing and is never deleted by a failed rental.

The same holds for a new volume (`--create-volume`): once a failed rental sees it listing an instance other than its own, it is recorded as kept, and no automatic cleanup deletes it, also after that instance is gone. It bills until you run `destroy-volume ID`, and every later `rent-instance` asks you to acknowledge it with the outstanding charges. A user list which names no user, or cannot be read, does not keep it. This has been checked only against simulated replies.

One real rental without a volume has worked through this command: the instance became ready, SSH login as root succeeded and `destroy-instance` removed it. One real run with volumes has also worked: `--create-volume`, then `--volume` with that volume, whose data was still there. Each was one host, so a rental on another machine may still fail; compute-ops then tries to destroy the instance, which can also fail, above all if this machine's disk or state is failing. If the reply to the create is lost and the instance cannot be identified, nothing is destroyed and it may keep billing. Watch the instance in the Vast console.

**Do not rely on this tool alone to see or stop spending.** Check running instances and volumes in the Vast console.

## Running

Use `compute-ops COMMAND`, or `bin/compute-ops COMMAND` from a checkout. `compute-ops --help` and `compute-ops COMMAND --help` need no configuration.

Every command takes `--config-file PATH`. `init-config` creates that file, by default at the standard XDG configuration location, never overwrites it and prints its path. See [setup](setup.md). The other commands need the file. The state directory comes only from its `state_dir` key; no flag overrides it.

## The fifteen commands

| Command | Arguments and flags | Success means | Exit codes |
| --- | --- | --- | --- |
| `init-config` | `--config-file` | A new private configuration file exists; its path is printed | 0, 1, 2 |
| `search` | `--provider` (required), `--gpu-count`, `--min-gpu-ram-gb`, `--disk-gb`, `--gpu-model`, `--volume`, `--volume-offers`, `--new-volume-gb`, `--filter`, `--json`, `--show-blacklisted` | Offers were listed, or none matched. Nothing is rented or reserved | 0, 1, 2 |
| `setup-check` | none | Every check passed | 0, 1, 2 |
| `status` | `--all`, `--charges`, `--json` | The report is complete, even if it lists issues | 0, 1, 2, 3 |
| `reconcile` | `--json` | No differences were found | 0, 1, 2, 3, 4 |
| `backup-state` | `--to PATH` | A verified backup was created; its path is printed | 0, 1, 2 |
| `migrate-state` | none | The state is current or does not exist; this release has no upgrade to apply | 0, 1, 2 |
| `restore-state` | exactly one of `--from PATH`, `--resume` | Recovery is complete | 0, 1, 2, 5 |
| `rent-instance` | `OFFER`, `--gpu-count`, `--min-gpu-ram-gb`, `--disk-gb`, `--image`, `--volume`, `--create-volume`, `--new-volume-gb`, `--volume-offer`, `--mount-path`, `--yes` | The instance is ready | 0, 1, 2 |
| `destroy-instance` | `ID`, `--yes` | The instance was destroyed; volumes are kept | 0, 1, 2 |
| `destroy-volume` | `ID`, `--yes` | The volume and its data were destroyed | 0, 1, 2 |
| `forget` | exactly one of `--instance ID`, `--volume ID`, `--rental-attempt ATTEMPT`; `--force` with `--instance` only | A local record was discarded; nothing was destroyed | 0, 1, 2 |
| `adopt` | exactly one of `--instance ID`, `--volume ID` | An existing tool-labelled resource was recorded | 0, 1, 2 |
| `record-host-key` | `ID` | An independently verified SSH host key was pinned | 0, 1, 2 |
| `blacklist` | `add --provider vast MACHINE_IDS [--reason TEXT]`, `remove --provider vast MACHINE_IDS`, `list [--machine-id MACHINE_IDS] [--text TEXT] [--json]`; `MACHINE_IDS` is a number, a comma-separated list, inclusive ranges, or both, such as `123,456-789,10,2` | The local [machine blacklist](state-and-recovery.md#machine-blacklist) was changed or listed; `search` hides and `rent-instance` refuses the machines on it | 0, 1, 2 |

`ID` and `OFFER` have the form `vast:<number>`. `ATTEMPT` is 32 hexadecimal characters.

## Exit codes and output

`rent-instance`, `status` and `reconcile` watch for [returned instances](#returned-instances).

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Refused, declined, failed or interrupted |
| 2 | Invalid usage |
| 3 | `status`, `reconcile`: an inventory, or requested billing, is incomplete |
| 4 | `reconcile`: differences found. An incomplete inventory (3) takes precedence |
| 5 | `restore-state`: recovery is still active |

For commands that can change things, exit 1 does not prove that nothing changed. Read the message.

`status` and `reconcile` also exit 3 when the API key cannot be read, the account is refused (a team key, for example) or the instance list fails. Read the provider errors in the report to tell these apart.

`status` and `reconcile` need existing state. With none at `state_dir` they exit 1 and print no report.

Results go to standard output. Errors, warnings and questions go to standard error. `setup-check` prints all its check lines to standard output, including failed ones. With `--json`, `status`, `reconcile`, `search` and `blacklist list` print JSON. `restore-state` prints its outcome to standard output for exit 0 and 5, otherwise to standard error. Ctrl-C exits 1 without a traceback; `rent-instance` and the destroy commands also say what may still exist. The one exception is the first Ctrl-C during a cleanup which a failed rental started by itself: it does not stop the cleanup (see [a failed rental](state-and-recovery.md#a-failed-rental)).

## Consent

A yes-or-no question is agreed to by typing `yes` or `y`. Anything else declines. Without a terminal the command line treats the question as unanswered. Some questions ask for something else, such as a fingerprint, or the word `retry` or `quit`; follow the prompt.

- `init-config`, `search`, `setup-check`, `status`, `reconcile`, `backup-state`, `blacklist remove` and `blacklist list` ask nothing.
- With no state yet, `adopt`, `rent-instance` and `blacklist add` first ask whether to create it and show where. The state stays even if the adoption or rental is then refused or declined. `blacklist add` creates it with the named machines already listed, and asks nothing when there is state.
- `forget`, `adopt`, `record-host-key`, `migrate-state`, `restore-state` and the question about new state accept only a terminal answer. They have no `--yes`.
- `destroy-instance` on an instance Vast has [never shown](state-and-recovery.md#seen-instances) sends the delete although it is not listed. If Vast acknowledges it and the complete list still does not have the instance, it counts as deleted. Otherwise, or if the API key is not shown to see every instance, it stays pending and the command exits 1. If an earlier delete of it was already acknowledged and the key is shown to see every instance, agreeing takes it as deleted and sends nothing.
- `destroy-instance` and `destroy-volume` show what would be lost. `--yes` confirms in advance, except while a restoration recovery is pending.
- `destroy-instance` reports success only once a complete instance list no longer shows the instance. After Vast acknowledges the delete it waits and reads the list, for an instance it has shown first after 2 seconds and then at growing gaps; with the default settings it waits at most 90 seconds, plus the time of the reads. An instance Vast has never shown is read only after each `cleanup_destroy_wait_seconds`, so with the default settings after 30, 60 and 90 seconds, because the list may only be behind. If an earlier acknowledged delete turns out to have removed it, it says so, sends nothing and exits 0. It exits 1 if the instance is still listed or cannot be read (see [deleting an instance](state-and-recovery.md#deleting-an-instance)).
- `rent-instance --yes` consents to the rental only. It never acknowledges outstanding charges, chooses to retry an unresolved creation, or answers the question that creates local state.

## Locks

One process at a time may change a state directory. A command that finds it busy normally stops at once; wait for the other command and retry. The exception is releasing an unresolved rental attempt after you have answered the question for it, in `forget --rental-attempt` or during `rent-instance`: that waits up to `lock_wait_seconds`. `blacklist list` takes no writer lock. Do not delete files in the state directory to clear a busy message.

A `Cannot guard` or `Cannot lock` message does not necessarily mean another command is running. It can also mean a problem with access to the state directory or with its contents. A `Cannot use state directory` message means the configured path cannot be followed to a directory, for example because a link on it is broken. See [symbolic links](state-and-recovery.md#symbolic-links).

Use one state directory for one account. Separate directories share no lock, records or pinned keys.

## Money

- Provider resources bill according to the provider's terms whether or not this tool knows about them.
- Destroying an instance does not destroy a volume.
- `forget` removes local records only. With `--force` it discards an instance's records although it is listed, cannot be looked for or its records contradict each other; an instance which still runs keeps billing and may go unnoticed (see [forcing a forget](state-and-recovery.md#forcing-a-forget)). A forgotten creation request may still succeed later and bill. Releasing a rental attempt destroys nothing then, but a later rental may automatically delete that rental's new volume. `forget --rental-attempt` can also ask you to dismiss a saved instance ID that is not proven to be the rental's; a wrong answer can leave an untracked instance billing (see [state and recovery](state-and-recovery.md#unresolved-evidence)).
- `restore-state` and `backup-state` change nothing at the provider.
- A search result reserves nothing, and its price may differ later.
- A rental spends money. A failed or interrupted one can leave resources running.

As soon as a new instance is recorded, `rent-instance` says on standard error, at a terminal or not, that the offer was accepted, then names the new instance, says that it now bills and how long startup may take (`readiness_timeout_seconds`). The number you rent by is the offer's; Vast gives the instance its own number, and commands such as `destroy-instance` need the instance's number. At a terminal it then shows each change of the state and message Vast reports, `no change` once a minute, and that a refused SSH key is being tried again. Standard output is unchanged.

Startup ends before the limit when Vast reports that it failed. This happens at once when the status is `exited`, `unknown`, `offline`, `error` or `failed`; an instance with no status is not treated as `unknown`. With any other status except `running`, a message containing the word "error" (in any letter case) ends startup once such messages have been seen for 30 seconds, counted across the wait for the endpoint and the wait for SSH. The text may change meanwhile. A read without such a message, or with the status `running`, starts the 30 seconds again, and a read that does not show the instance changes nothing. The result shows the status, and the message cut after 200 characters. In the message, IP addresses, the number in `port N` and a port written directly after such an address are replaced; host names are not detected. The instance is then destroyed as after any failed rental. Nothing else is rented automatically; try an offer on another machine. The 30 seconds is this tool's choice, not a figure from Vast.

A new instance is labelled `compute_ops_` and 8 hexadecimal digits, 20 characters in all. Before each create, `rent-instance` takes a name which is in none of its own records and on no instance in Vast's current list. If a name is taken it waits 5 seconds and tries another; after three taken names, or if the list cannot be read completely, nothing more is created and the command says so. A complete tool label is `compute_ops_` followed by those 8 digits, or by the 32 which earlier releases used.

Before it asks about charges or consent, `rent-instance` checks that `ssh` and `ssh-keygen` can be started, and refuses if not, naming the program; install the OpenSSH client. Unfinished earlier work is done before this check.

Once a create request has been sent, any ordinary error, also a local one such as a full disk or a damaged state database, leads to the same cleanup: it tries to destroy the instance and any new volume. One line on standard error says so first, and what Ctrl-C does now: the first press does not stop a cleanup which started by itself, a second one does (see [a failed rental](state-and-recovery.md#a-failed-rental)). This does not always work. It sends no delete it cannot first record, none for an instance whose ID is not proven, and none while the saved host-key file cannot be checked (for example because `ssh-keygen` has stopped working). Read the final result. It says which instance may still exist and be billing, and what to do: destroy it in the Vast console, or run `destroy-instance` once the local problem is solved. If cleanup itself fails, the result gives both reasons, the ID and label, and says that the instance was not destroyed, or, if a delete was already sent, that its deletion could not be confirmed here: check the console first, and destroy it only if it is still listed. A rental whose readiness is already recorded is reported as ready and kept, with a note of what went wrong afterwards. An error before any create request is reported as it is, and nothing is cleaned up.

A refused key is tried again while the instance starts. Once Vast has reported it `running`, the first refusal begins a period of up to 600 seconds in which it is still tried again; an unanswered attempt in between does not restart the period. The startup limit (`readiness_timeout_seconds`) still applies and can end the wait sooner. The 600 seconds is this tool's choice, not a figure from Vast. A changed host key ends the wait at once. A rental whose SSH login did not succeed says why and tries to destroy its instance. It quotes one line of what `ssh` said, without the host, port or key path, or, where Vast reported that startup failed, Vast's status and message as described above.

While `rent-instance` waits for a new instance, it compares the hourly price and allocated disk that the provider reports with the terms you accepted. Prices may differ by up to 0.001% of the accepted price; disk sizes must be equal. A difference is warned about on standard error as soon as it is seen and again in the final result, with both values, the instance ID and the command that destroys it. The command is left out once a failed rental has removed the instance. The first readable value of each is used; later changes are not compared. A value that was not reported or could not be read is said not to have been compared. The check never fails the rental, destroys anything, changes the exit code or the accepted terms, and is not saved. It does not cover `adopt` or later reports.

## What reports can and cannot tell you

- An incomplete inventory does not show that a resource is absent.
- `status` and `reconcile` list every instance and volume that Vast lists and that carries this tool's label or has a record here; the others are only counted, unless `status --all` is given. A record of something Vast does not list gets no row. A missing instance or volume is reported as an issue once its list is complete. A volume list counts as complete when it was read without a fault; Vast is not proven to list every volume. A recorded one whose label was changed or removed stays listed, with its accepted price, estimates and charges, and both labels are shown. If the new label is not this tool's, no connection details are given. For a recorded volume with accepted terms, a note (`Changed sizes` in Markdown, `size_difference` in `--json`) shows both sizes whenever the size Vast lists now differs from the size bought; it is absent when the listed size is unknown, and it changes no exit code.
- For a listed, recorded instance with this tool's label and a reported address, `status` shows the SSH command once its host key is recorded. If no key is recorded, it shows the `record-host-key` command instead. The login user is the one Vast names, or `root` if it names none. If the name is unusable, no connection details are given.
- Reports read billed charges only with `status --charges`, over the last `charges_lookback_days` days. Their coverage is never claimed to be complete. Reports cover only listed resources, so charges of destroyed resources are not shown; check the provider's billing page.
- Vast totals charges over whole UTC days. Reports count them from the day on which the requested window starts through the day of the report, which can reach back before the window. Both the requested window and the covered one are shown; the latter is not established if the list could not be read whole. End times are excluded, in JSON too, so a covered period of Vast charges ends at the midnight after the report day. A Vast charge which names no currency is taken to be in US dollars. This is an assumption, not a statement by Vast. The readable report writes such amounts with `$`; JSON says `USD`.
- `destroy-instance` shows any bandwidth billed so far, and says "none shown yet" for a direction Vast lists no charge for. A non-zero amount below a cent is never shown as `$0.00`. If the charges cannot be read, or Vast reports no usable start time, it says that they are unavailable and why, which does not mean zero, and goes on to the confirmation.
- A missing amount is unknown, not zero. `status --charges` says "none shown yet" only when the whole list was read and holds nothing for that resource; the lookup still counts as incomplete (exit 3).
- Estimates use the accepted terms and projections describe future spend. Neither is a charge. A total can be partial.
- For a recorded instance, `status` also shows the current hourly price the provider reports, which includes the instance's disk, or `unknown`. It does not replace the accepted price and enters no estimate or total.
- An instance is shown as `provisioning`, `starting`, `running`, `rebooting`, `stopped`, `frozen`, `offline`, `failed` or `unknown`. A state Vast reports as null shows as `provisioning`. A missing or unrecognised state shows as `unknown`, with the provider's own word if it gave one. None of these states prevents `destroy-instance`. `forget` without `--force` still requires that the instance is no longer listed.

### Issue types

`status` and `reconcile` report the same issues, each with advice:

| Type | Meaning |
| --- | --- |
| `unexpected_disappearance` | A recorded resource is missing from a complete list, and no deletion was requested |
| `gone_after_destroy` | A recorded resource is missing from a complete list after a deletion was requested |
| `destroy_failed` | A deletion used up its tries, or was acknowledged, and the resource is still listed |
| `destroy_uncertain` | A deletion may or may not have taken effect |
| `unresolved_creation` | The outcome of a creation request is unknown |
| `unrecorded_resource` | A listed resource has this tool's label but no record here |
| `late_resource` | A resource appeared after its creation attempt was released |
| `incomplete_readiness` | A rented instance lacks evidence that its startup finished |
| `interrupted_operation` | Work stopped unfinished, and no process is running it |
| `orphaned_host_key` | A saved host key has no instance record |
| `unseen_instance` | Vast has never shown an instance created from here |
| `returned_instance` | An instance this state let go of is listed again |
| `contradictory_records` | The saved records of an instance contradict each other |

## Returned instances

Two kinds of listed instance stop a rental: one this state let go of, and one that carries this tool's label although this state has no record of it (see [instances without a record](#instances-without-a-record)).

An instance recorded as gone, deleted or forgotten, or whose rental attempt was released, can appear in the provider's list again and bill. The list is compared by instance ID and by the exact label. A released rental attempt's unproven candidate ID counts as that instance's ID whatever its label, unless you dismissed it or another attempt is confirmed with it. An instance with a current record that does not say it is gone is not one, and neither is one whose acknowledged delete is still being confirmed.

- `rent-instance` reads the complete instance list before it asks you, and again before anything is created. It stops if such an instance is listed, or if the list cannot be read completely, also when unfinished earlier work stops the run. It names the instance, what was recorded, and its current and accepted rate (`unknown` when not established, which does not mean zero). The returned instance is not deleted automatically. Unfinished earlier work, which runs first in the same command, may still delete other resources.
- A volume that a rental created for an instance is not deleted by that rental's cleanup, or by resuming an interrupted `destroy-volume`, while the instance or its label is listed or the list cannot be read completely. `destroy-volume` itself refuses in the same cases until that rental's cleanup is settled.
- Before it asks, it also lists the other instances without a local record (see [instances without a record](#instances-without-a-record)).
- A rental is refused before it asks for consent if the API key is not shown to see every instance, because one could already exist and bill unseen. The key is checked again after consent. With such a key, `status` and `reconcile` warn in their Markdown report, not with `--json`, that an instance may exist without being listed. So do the questions of `forget` and retry-or-quit about an instance, `destroy-instance` where it closes or refuses an unlisted instance without sending a delete, and the cleanup of a rental where it finds an instance gone. If the key stops passing while such a question waits, the answer is refused; run the command again. Where a text about a missing volume mentions the key, it warns whatever the key.
- `status` and `reconcile` report a `returned_instance` issue from the same list, and nothing from a list that is incomplete. A released attempt that turned up keeps its `late_resource` issue, which says that it blocks rentals.
- A rental is also refused, before it asks and again after consent, while the saved records of any instance contradict each other. `status` and `reconcile` report this as `contradictory_records`, whether or not the instance is listed (see [contradicting records](state-and-recovery.md#contradicting-records)).

Rentals stay blocked until you destroy the instance with `destroy-instance ID`, or deliberately keep it with `adopt --instance ID`. Keeping it needs its complete tool label; if the label was changed or removed, restore it in the provider's console first. Keeping is refused, and not offered, while another listed instance carries the same label, this state still records such an instance that is not listed, an unresolved rental attempt names the instance, or a deletion of it is pending. The message says what clears each.

An instance without a complete tool label which never had a record here, and was destroyed here, is recognised only until that destruction is archived.

### Instances without a record

A listed instance whose label is this tool's complete label, and which this state has no record of, also stops the rental. A restore or lost state can remove a record. The instance may belong to another state directory that uses the same account, so check it before destroying it. The message names the instance, its label and its current rate. It is not deleted automatically. Neither `--yes`, acknowledging charges nor finishing a restoration recovery lifts this. `status` and `reconcile` report it as `unrecorded_resource` and say that it blocks rentals. Destroy it or keep it as above. An instance with another label, another tool's prefix or an incomplete label does not stop a rental, and neither does a volume.

Before a rental, volumes with this tool's label and without a record are only counted in a warning. If the volume list cannot be read, `rent-instance` says on stderr that it could not check for them, and does not stop for that.

Every listed instance without a local record is still shown, whatever its label, with its ID, label and current rate (`unknown` when not established, which does not mean zero). One of them may be the instance of an earlier unclear request whose label was changed. Others may be your own or belong to another state directory, so check them in the provider's console. They are shown before `rent-instance` asks, in the retry-or-quit question, and in the question of `forget --rental-attempt` for an instance. They are never taken to be the lost instance, and they alone block nothing. If one that was not shown is listed after you answer, nothing is created or released; run the command again to see it.

## Examples that rent nothing

These do not rent, destroy or change anything at the provider. `search` and `setup-check` read your API key from `pass` and contact the provider. `status` and `reconcile` also read the key, check the account and list resources. The `blacklist` commands use only the local state and contact no provider, with one exception: `add` with no state reads the key and checks the account before it asks whether to create the state. `remove` needs existing records, and `add` and `remove` change the local list.

```sh
compute-ops --help
compute-ops search --provider vast --gpu-count 1 --min-gpu-ram-gb 24 --disk-gb 64
compute-ops search --provider vast --gpu-count 1 --min-gpu-ram-gb 24 --disk-gb 64 --filter vast.verified=true --filter vast.region=DE --json
compute-ops search --provider vast --volume-offers --new-volume-gb 100
compute-ops setup-check
compute-ops status
compute-ops reconcile --json
compute-ops blacklist list
compute-ops blacklist add --provider vast 123,456-789,10,2 --reason "slow disk"
compute-ops blacklist list --machine-id 456-500
compute-ops blacklist remove --provider vast 456-500
```

Search filters are `vast.machine_id=N` (both modes), `vast.verified=true|false`, `vast.min_reliability=0..1` and `vast.region=CODE` (instances only).

The filter is `vast.verified`; the status of each offer is shown as `vast.verification`, in search results and before you accept a rental. It is one of:

- `verified`, `deverified` or `unverified`, as Vast reports it. Vast shows a [temporarily deverified host](https://docs.vast.ai/host/verification-stages) as unverified.
- `unknown`: the offer reported none of those three. Do not treat it as verified.

`search` leaves out offers on [blacklisted machines](state-and-recovery.md#machine-blacklist), and its last line says how many. `--show-blacklisted` hides nothing and adds a `Blacklisted` column with each entry's reason. The list is read from `state_dir`, and a search does not require one; with no records there yet the list is empty. If the list cannot be read, for example because `state_dir` is not set or the state is damaged or from an older release, every offer is shown, a warning on standard error says why, and the exit code stays 0. `--show-blacklisted` then adds no `Blacklisted` column, because no reason is known. With `--json`, `blacklist` holds `applied` (false when the list could not be read; true with no records), `problem` (that reason, or null) and `hidden` (a count), and each offer has `blacklist_reason` (text or null). Search returns at most 100 offers, and that limit applies before any is hidden, so fewer can be shown.

`rent-instance` adds a machine to the list by itself when Vast reports that the startup failed, or when the startup limit is reached and the last SSH login attempt was not refused. It adds nothing otherwise, and the entry stays until you remove it with `blacklist remove`; see [when a rental adds a machine](state-and-recovery.md#when-a-rental-adds-a-machine). The limit cannot tell a machine which does not answer from a network of your own which blocks SSH; if several rentals in a row end that way, look at `blacklist list`. This has been tested only with simulated replies.

`rent-instance` refuses a listed machine even where a search showed it. It refuses before it asks for your consent and checks again up to the create request. The message names the machine, the date and reason of the entry, and the `blacklist remove` command which removes it. It also refuses every rental while any entry cannot be read, and refuses an offer which names no machine while the list has entries for the provider. `--yes` changes none of this.

After a search with `vast.verified=true` or `false`, a warning on standard error counts the offers in the results that are not shown to match: `true` expects `verified`, `false` expects `unverified` or `deverified`. Those offers stay in the results. Offers hidden because their machine is blacklisted are neither counted nor shown. After you accept a rental, the offer is read again before the create; if its status has changed, the rental is refused. A change after that last read is not noticed.

## Safe troubleshooting

1. Run `compute-ops setup-check` and read every line. A failed account check or `state directory` line names the reason.
2. Run `compute-ops status`. With no state, it exits 1 and prints no report.
3. Look at running resources and charges in the Vast console, especially before `forget`: an API key with limited permissions can hide resources. `setup-check` fails its account check if the key is not shown to see every instance.
4. Keep the state directory as it is. Do not edit or delete files in it.
