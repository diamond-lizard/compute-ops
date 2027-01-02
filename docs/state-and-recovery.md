# State and recovery

See the [README](../README.md), [setup](setup.md) and [commands](commands.md). Read [the account check](../README.md#the-account-check) first: it applies to most of what follows.

## The state directory

`state_dir` in the configuration names it. It holds the local database of records and the pinned SSH host keys, and by default the backups. The database also has a machine blacklist, kept with the [`blacklist` commands](#machine-blacklist) and [added to by some failed rentals](#when-a-rental-adds-a-machine); searching hides the machines on it and renting refuses them.

It must be on persistent local storage, available at the same path after every restart. The program does not check this. Providing it, including the source of any bind mount, is up to you.

From the command line, new state is created by `adopt`, `rent-instance` or `blacklist add`, each only after a question at a terminal, or restored from a backup. With no state, `status` and `reconcile` exit 1 and print no report.

### Symbolic links

`state_dir` may be, or go through, a symbolic link. Each command finds the real location once, when it starts, and works only there, so changing a link does not redirect a command that is running. Messages may show the real path.

A path containing `..`, a broken link, a loop of links and anything that is not a directory are refused. Symbolic links inside the state directory are still refused. A broken link is never treated as a place for new state, so a disk that is not mounted usually shows as a refusal. A link that leads to the mount point's own empty directory, or to any other empty directory, shows as missing records instead. So does a `state_dir` written directly below a mount point whose disk is not mounted: new records are then offered, so check the mount before you answer.

The program does not remember the real location between runs. If a link later leads somewhere else, the next command uses that place. It also does not sync the link itself, so make sure the link survives a restart.

## The question before new records

When `adopt`, `rent-instance` or `blacklist add` finds no records, it shows the real state directory and, if a link is involved, the configured path that leads to it. It then says what a yes will do: create a new database for the records, tied to the Vast account and without anything from an earlier database; create the state directory first, if it does not exist; and sync to disk any unwritten changes in the state directory and in each directory above it, up to the storage it names. Nothing is copied, your other files are left alone, and nothing changes at Vast. For `blacklist add`, the new database holds the machines you named on the blacklist and nothing else of yours.

**If you have rented or adopted anything with this program before, answering yes is usually wrong.** Your earlier records are then missing or somewhere else, those instances and volumes may still be billing, and new records would not show them. Answer no, then check `state_dir`, where a link leads and that the disk is mounted. Answer yes only if you mean to start again without the earlier records and have checked on Vast's website what still exists.

## Storage questions

Before state is first created, and before `restore-state --from` installs a backup, you are shown the storage the program found: the highest readable directory above the real state directory on the same mount. If a link is involved, the configured path is shown too. A yes lets the program sync to disk any unwritten changes in the state directory and in each directory above it, up to and including that storage, to help the records survive a crash. This syncing copies nothing.

- If the location is verified to be where a mount begins, or the root of the filesystem, the ordinary question is enough.
- If the program cannot read the parent directory, or the parent is on another device under the same mount, it says which entry it cannot verify or sync. Agreeing then also declares that this entry was set up and synced to survive a crash before now. If you cannot honestly declare that, decline.

The question needs a terminal; `--yes` does not answer it. Declining changes no state. The real state directory must not itself be a mount point; use a directory inside the mount. After the answer, the program looks at the configured path again. If it leads somewhere else, or the storage location changed, nothing is published.

`restore-state --resume` asks no storage question.

## Backups

```sh
compute-ops backup-state
compute-ops backup-state --to /srv/backups/compute-ops-example
```

The backup is a new directory. Without `--to` it is created under `backups/` in the state directory, with a name made from the UTC time and a random suffix.

With `--to`, the path must not exist yet. Its parent must already exist, contain no symbolic links and not be writable by others unless it is a suitable sticky directory. Choose a place outside the state directory. The only accepted place inside it is directly in its existing private `backups/` directory.

A backup kept in the state directory is lost together with it, so also keep a copy on other storage.

| Backed up | Not backed up |
| --- | --- |
| The state database, including the machine blacklist | The configuration file |
| SSH host key pin files | SSH keys |
| | API keys and other credentials |

The tool does not encrypt backups. Protect them like the state itself.

`backup-state` reads only `state_dir` from the configuration, contacts no provider, does not change the live records and never overwrites. It does not create state: with none, it fails. A warning about a pin discrepancy means the file was kept as found and is not trusted.

## Machine blacklist

The list names machines you want to avoid, each by provider and machine number. **`rent-instance` refuses a listed machine**, also with `--yes`. `search` hides its offers and says how many; `--show-blacklisted` lists them with their reasons.

If the list cannot be read, `search` shows every offer and warns on standard error that the list was not applied, while `rent-instance` refuses every rental. With no records yet, the list is empty. See [commands](commands.md#examples-that-rent-nothing).

`add`, `remove` and `list --machine-id` take one machine number, a comma-separated list, inclusive ranges with a dash, or both. `123,456-789,10,2` means 337 machines. A number given twice or covered by two ranges counts once. Write it without spaces; if any part is malformed, nothing is done and the command says which part.

```sh
compute-ops blacklist add --provider vast 123,456-789,10,2 --reason "slow disk"
compute-ops blacklist list --text disk
compute-ops blacklist list --machine-id 456-500
compute-ops blacklist remove --provider vast 456-500
```

**Removing a range also removes older entries in it and entries the program added.** Look at what the range holds with `list --machine-id` before you `remove` it.

- These commands read only `state_dir` from the configuration, use no API key and contact no provider, except where `add` finds no records. With no records, `list` says so and exits 0, `remove` exits 1, and neither creates any.
- With no records, `add` asks at a terminal whether to create them, with the same question a first rental asks. For this it also reads the provider settings and your API key and checks which account the key belongs to. A yes creates the records with the machines listed. There is no way to agree in advance. If you decline, if there is no terminal, or if the account cannot be checked, it exits 1 and creates no records. If another command creates records while the question waits, the machines are added to them, provided they belong to the same account.
- `add` makes entries of yours, all with the current time and the same reason. One `add` covers at most 1,000 machines, and either all of them are added or none. Without `--reason` the entries say that no reason was given. The reason is stored as one line, with unprintable characters shown as escapes, and is cut after 200 characters. A machine which is already listed keeps its entry. For one machine `add` shows that entry; for several it says how many were added and how many were already listed, and `list --machine-id` shows them.
- `remove` takes off any entry, also one the program added, and takes a range of any size. It says how many of the machines were not listed. It exits 1 if none of them was listed, and still exits 0 if only some were not.
- `list` shows every entry with its date in UTC, who added it, the reason and, for an entry the program added, the instance and the provider's message. `--machine-id` keeps only the machines you name, over a range of any size. `--text` is plain text, not a pattern, looked for without regard to case in the reason and the provider's message. With both, an entry must fit both. With either, it says how many entries it left out. `--json` prints one object with `records` (false when there are no records), `entries` and `left_out`.
- `add` and `remove` are refused while another command holds the writer lock, and while a restoration recovery is pending. `list` works in both cases.
- A damaged entry makes `list` fail, and also an `add` which names that machine, which then adds nothing; `remove` still takes it off. While it is there, every rental is refused and `search` hides nothing.

### When a rental adds a machine

A rental adds the machine of its instance by itself in two cases only:

- Vast reports that the startup failed.
- The startup limit (`readiness_timeout_seconds`) is reached. Nothing is added if the last SSH login attempt before the limit was refused.

Nothing is added for a login refused for its whole retry period, an interrupt, an offer that is gone, a refused create, a local error such as a missing `ssh` program or a state database that cannot be written, or a rental that cleanup finds ready. Recovering an earlier rental adds nothing either. One exception: if the startup had already failed when you pressed Ctrl-C and the cleanup then ran to its end, the machine is added.

**The program cannot tell a machine which does not answer from a network of your own which blocks SSH.** Both reach the startup limit and add the machine. If several rentals in a row end that way, check that your network lets SSH out, and look at `blacklist list` for entries to remove.

The entry is written after cleanup has ended, whatever cleanup's outcome was. It holds the reason, the instance ID and what Vast last said about the status, and it is marked as added by the program. The result says that the machine was added and shows the command that removes it. The entry stays until you remove it with `blacklist remove`. A machine which is already listed keeps its entry. If the entry cannot be saved, or it cannot be confirmed that it was, the result says why and shows the `blacklist add` command; the report of the cleanup and the exit code do not change.

For most other failed rentals the result shows the `blacklist add` command, if the offer names a machine. It is yours to use or not. A rental which failed because another instance is listed on its volume does not show it: the machine is not at fault, and it holds the volume.

These rules have been tested only with simulated replies.

## Saved host keys

**Restore only backups you trust.** Restore carries forward saved host-key evidence. It does not automatically make every saved key usable for SSH:

- A pin is carried over only if it matches the recorded key and nothing marks it as discrepant. Others are left out, with a warning.
- A carried pin stays marked as carried: the restored installation never confirmed it. It is not turned into an ordinary pin by the restore.
- Reports are designed to show a carried pin separately, with its saved address, only for a recorded instance of a verified account and only while the file still matches exactly. An unverified account is shown none.

`record-host-key` is designed to pin only a key that matches a fingerprint you obtained independently of this tool. If Vast lists a label for the instance other than the recorded one, or none, its question warns you and shows the difference; the recorded label is not changed. If the label changes while you answer, nothing is recorded.

## Migration

`compute-ops migrate-state` upgrades local state to a newer schema after a verified backup. It reads only `state_dir` and contacts no provider. This release has no upgrade to apply. With no state, or with current state, it reports that and changes nothing.

This release does not upgrade older state. State with an older schema is refused and left unchanged. Other commands that use the state, `status`, `reconcile` and `backup-state` included, refuse it too. The program never deletes a state directory.

Either keep using the release that wrote the state, or start again with a new state directory. Before you start again, run `status` with the release that wrote the state, then check on the provider's website that nothing recorded in the old state still exists or bills: new records will not show it.

State with a newer schema is also refused unchanged; use a newer release.

## A failed rental

After a create request has been sent, a rental that fails for any ordinary reason tries to clean up what it rented, once, instance first; one whose readiness is already recorded is kept and reported as ready. A failing local machine can prevent that: nothing is deleted without first being recorded, an ID that is not proven to be the rental's is never deleted, and an unreadable saved host-key file stops the cleanup. The result then names each instance or volume that may still exist, and you can destroy it in the Vast console, or run `destroy-instance` or `destroy-volume` once the problem is solved. A later `rent-instance` also takes up the cleanup of an unfinished rental: after an acknowledged delete it only reads the list, otherwise it tries again. Neither is certain to end the billing. While the instance create is unresolved, delete the rental's new volume only after nothing with the instance's label is listed and you have released the attempt with `forget --rental-attempt`. A later `rent-instance` may then delete that volume automatically.

If a create request stays unresolved and no retry is offered, the result includes a `Next step:` line: what to look for in the Vast console, `status` and `reconcile`, and `forget --rental-attempt` for that attempt. It names no such command if the attempt's record cannot be read. If the cleanup itself fails too, there is no such line: the result then says what may still exist and what to do about it.

A new volume which lists an instance other than the rental's own, at the mount check or when a cleanup looks, is recorded as kept before anything more is deleted. No delete is sent for it, also on a later run after that instance is gone; it may still be billing, and only `destroy-volume` deletes it. While the rental's own instance ID is unknown, a single listed user may be that instance. If the instance list shows it with the label sent for the rental's instance, the volume delete is only held back: nothing is recorded, that instance is not deleted on this ground, and a later run may delete the volume. With any other label, or one that cannot be read, the volume is recorded as kept.

Every later `rent-instance` shows a volume so recorded with the outstanding charges and asks you to acknowledge it, until it is destroyed or its record is removed with `forget`.

Before the cleanup sends its first request, one line on standard error says why startup ended, what it is about to clean up, with the instance ID where it is known, and what Ctrl-C does. It is shown at a terminal or not. Where a create is unresolved it says that nothing is deleted now. Where the saved host key still has to be checked it says that the rental is then deleted or kept. It does not promise that anything will be deleted: the final result says what was.

- A cleanup which started by itself is not stopped by the first Ctrl-C. A line says that the cleanup continues, or the deletion once a delete has been sent. Press Ctrl-C again to stop it.
- A cleanup which your Ctrl-C started is stopped by the next one.
- A program which uses the library and handles Ctrl-C itself, or rents outside its main thread, keeps its own handling.

Stopping the cleanup may leave an instance billing. The next `rent-instance` takes it up as described above, which may not end the billing. Check the Vast console. After a Ctrl-C during a cleanup, no retry of an unclear create is offered in the same run.

A startup that Vast reports as failed, by the instance's status or by an error message that lasts 30 seconds, is such a failure: the wait ends before the startup limit and the instance is destroyed in the same way. [Commands](commands.md) says which reports count.

After such a failure, and after the startup limit is reached, the rental may also [add the machine to the blacklist](#when-a-rental-adds-a-machine).

## Deleting an instance

Vast acknowledging a delete does not show that the instance is gone. After an acknowledgement, the tool saves it and then reads the complete instance list. For an instance Vast has shown, it reads at growing gaps: after 2, 5, 10, 20, 40, 60 and 90 seconds of waiting. So the first check comes after 2 seconds. The limit of this waiting is `cleanup_destroy_attempts` times `cleanup_destroy_wait_seconds`, as recorded when the deletion began. With the default settings (3 and 30) it is 90 seconds. For an instance Vast has shown, these two settings do not set the number of reads. With another limit, the list is read at each of these points that comes before the limit, and once more at the limit. Beyond 90 seconds it is read every 30 seconds. An instance Vast has [never shown](#seen-instances) when this waiting starts is read only after each `cleanup_destroy_wait_seconds`, at most `cleanup_destroy_attempts` times: with the default settings after 30, 60 and 90 seconds. It may only be late in the list, so its absence says less. Seeing it during the waiting does not change these times. A read that fails counts as unknown, and checking continues. The tool says on standard error that the delete was acknowledged and how long it may wait, and shows progress at a terminal. It stops at the first list without the instance, and only then removes the record and host key and reports the instance destroyed. The time that the reads and their retries take is not part of the limit.

No further delete is sent after an acknowledgement, also not after an interruption. If the instance is still listed after the last read, the command says so and exits 1; it may be billing. If no read could be completed, it says that the instance's existence is unknown. In both cases the record is kept and a failed rental keeps its new volume.

- The check before a rental reads the list again. An instance that is absent is recorded as deleted. One that is still listed is shown as an outstanding charge that you must acknowledge. If the list cannot be read completely, nothing is rented. If a failed rental's instance is found absent here and it had a new volume, that run stops and asks you to run the rental again, which deletes the volume. An instance found only by the rental's label (the old ID is gone, or the attempt was released) can have such an unconfirmed delete too: while it is listed, the new volume is kept and is shown with the outstanding charges.
- `destroy-instance` looks again too, and takes the complete list over a single read that shows nothing. If the instance is absent, it asks you to confirm, records it as deleted and sends nothing; this needs no `cleanup_destroy_attempts` or `cleanup_destroy_wait_seconds`. If it is still listed, it asks you to confirm a new delete with a new set of tries. If the list cannot be read, it changes nothing.
- `status` and `reconcile` report the deletion as acknowledged: the issue's `stage` is `delete_acknowledged` and its `remaining` is empty (`null` in JSON), because no further try will be made. This differs from a deletion whose tries are used up.

This applies to instances. An acknowledged volume delete counts at once. A new volume whose delete a failed rental still owes is sent that delete, even if the volume list does not show it, before its absence is accepted.

## Seen instances

An instance created from this state is *unseen* until a read of the account, made after the create request was sent, returns its ID. The reply to the create request does not count. An unseen instance may exist and bill. Instances you adopted by hand are not affected.

A read that returns the instance records it as seen: startup, the check before a rental, `destroy-instance` on a listed instance, `record-host-key`, and `adopt --instance`. `status` and `reconcile` record nothing.

Only one thing Vast reports settles an unseen instance: it acknowledged the delete, and a complete list read afterwards does not have the instance. The tool then takes it to be deleted, says once that it never appeared, and allows new rentals. The list counts only if the API key is shown to see every instance, because a restricted key may be the reason the instance never appeared. A missing read, a list without the instance, a not-found reply or an acknowledged delete is not enough alone. No time limit ends this.

- **Rentals are refused.** The message names the instance, its label and accepted hourly rate. Neither `--yes` nor acknowledging charges changes this. A rental that sees the instance for the first time records it, handles the earlier rental and stops without renting.
- **Startup keeps looking.** An instance that is not visible yet is looked for until the readiness deadline. A read that misses an instance already seen fails the rental only if a complete listing omits it too. A startup that Vast reports as failed ends the rental as [above](#a-failed-rental).
- **Its delete is still sent.** A failed rental, and `destroy-instance` after its usual confirmation, send the delete although Vast does not list the instance. Tries are limited as usual; an acknowledgement ends them. The list is then read [at the slower times for an instance never shown](#deleting-an-instance). If the instance is absent, it counts as deleted, and a failed rental then deletes the new volume it created. After `destroy-instance`, that volume is deleted by the next `rent-instance`, without another question. After a restore nothing deletes it automatically: it bills until you run `destroy-volume`. A volume you already had is never deleted this way. If the delete was not acknowledged, the list cannot be read completely or the key is not shown to see every instance, the instance stays pending and the new volume is kept. If Vast cannot be read, nothing is sent.
- **An acknowledged one is checked again.** With a key that is shown to see every instance, the check before a rental and `destroy-instance` read the list again, and settle an instance that is still absent without sending another delete. With any other key it stays pending, and agreeing to `destroy-instance` sends another delete.
- **Its own volume is kept.** `destroy-volume` refuses the new volume of a rental while that rental's instance is pending, also after a restore. It warns before its question if any other volume, or one left by a forgotten instance, was attached to an instance that was never seen.
- **`status` and `reconcile`** name an unlisted unseen instance as never shown and possibly billing, not as a stale record.

A failed rental's instance that was seen and is no longer visible also gets a delete before its absence counts. It is sent again if a run stopped before any reply to it was recorded. `destroy-instance` does the same while Vast does not list that instance: its question says so and that agreeing sends the delete.

### Forgetting an unseen instance

If the instance is neither seen nor settled by an acknowledged delete, only `forget --instance` ends the pending state. Check the Vast console first: forgetting does not prove the instance is gone, and it may still be billing.

Without [`--force`](#forcing-a-forget) it needs an answer at a terminal and a complete listing without the instance, both before the question and after it. It removes the local record and host key and lets new rentals start. The rental attempt, instance ID and label stay on record, and a restore is refused if the backup does not hold them (see [Restoring](#restoring)). No volume is deleted, and automatic cleanup of that rental ends. For a volume the rental created, the command to delete it is shown; a volume you already had is only named.

### Forcing a forget

`forget --instance` without `--force` refuses in three cases: Vast still lists the instance, the instance list cannot be read completely, or the saved records of the instance contradict each other. Three records name an instance: its instance record, its host-key record and, for a rented one, its rental attempt. When they name different IDs, or another instance's records are mixed in with them, compute-ops does not decide which is right. It lists every ID and label it found. `destroy-instance` refuses such records too.

Each refusal gives the safer step first: destroy a listed instance, try again later, or check the Vast console for every ID and label shown. After that,

```sh
compute-ops forget --instance vast:12345 --force
```

discards this instance's records anyway. **An instance which still runs keeps billing and may go unnoticed.** Nothing is sent to Vast.

- It works for instances only. You can name the instance by the ID in any of its three records. If that ID leads to the records of more than one instance, the one whose instance record or rental attempt names it is meant. If several do and none of them has an ID which no other claims, such as two instances whose rental attempts were swapped, the one whose instance record has the ID is meant. Otherwise the command refuses and names the IDs to use instead.
- It reads the records and the instance list, looks for every ID and label, and puts anything listed, unreadable or contradictory into the question. It always needs an answer at a terminal. After the answer it verifies the account and reads both again, and refuses if the records changed or a problem appeared which the question did not show.
- It removes the instance record. A host-key record is retired only if no other instance record holds or needs it. Open deletions of the IDs which its instance record or rental attempt names are closed as forgotten, except as below; a delete already sent may still take effect. Automatic cleanup of its rental ends and its volume is kept. For a volume the rental created, the command to delete it is shown; a volume you already had is only named. An unfinished `destroy-volume` which you confirmed earlier is not cancelled. The question names each of these. A rented instance's rental attempt, ID and label stay on record; an adopted one has no attempt, so only its retired host-key entry stays.
- If another instance record or attempt claims the ID which the rental attempt names, the attempt may be the other instance's. Nothing is recorded as gone, and open deletions of that ID stay open. The rental's automatic cleanup still ends: forgetting never authorises deleting a volume.
- The instance is recorded as gone only if it was seen before, the complete list omitted every ID and label both times and the API key sees every instance.
- If it is interrupted while removing a host key, run the same command again. It also finishes other host-key removals which were left unfinished, and the question lists them.
- It does not override a busy state directory, state which cannot be read, another account or a missing record.

Afterwards a never-shown instance no longer blocks rentals. One which is listed, then or later, stops the next rental as described under [returned instances](#returned-instances), and `adopt --instance` can record it afresh. Where two instance records held each other's host-key records, or their rental attempts were swapped, forcing one of them leaves the other still contradicting itself, and `adopt` of the first is refused until the other is forced too.

### Contradicting records

The database's own rules prevent an instance's three records from naming different IDs, so if they do, something outside compute-ops changed or damaged it. A new rental depends on the same database to find and destroy its instance later. While such records remain, `rent-instance` therefore refuses, and neither `--yes` nor acknowledging charges changes that.

`status` and `reconcile` report each set of such records once, as `contradictory_records`, with every ID and label found. They do not say which record is right. Records of two instances which are mixed up count as one set.

1. Check the Vast console for every ID and label shown.
2. Run the `forget --instance ID --force` command which the message names (see [forcing a forget](#forcing-a-forget)). A mixed set can need it once for each instance; the next report says what is left.
3. If an instance is still listed afterwards, destroy it or keep it with `adopt --instance`.

If the message says that no command can clear the records, they are damaged in other ways too. Destroy the instance in the Vast console if it is not needed. This state cannot rent again; keep the state directory as it is. Restoring a backup does not help at present, because a restored state cannot yet finish its recovery for Vast (see [restoring](#restoring)).

## Returned instances

An instance recorded as gone, deleted, forgotten or released can appear in Vast's list again. It may be billing, so a new rental stops and names it (see [returned instances](commands.md#returned-instances) for what is checked). A rental also stops for [any instance with this tool's label and no record](commands.md#instances-without-a-record), such as one whose record a restore or lost state removed. Destroy it with `destroy-instance`, or keep it on purpose:

```sh
compute-ops adopt --instance vast:12345
```

It works with or without a remaining record, and needs the instance to carry its complete tool label. Before asking about an instance this state let go of, it says what was recorded about it, that keeping it lets rentals start again and that it keeps billing. Afterwards the instance has a manual record and no longer stops rentals. Earlier rental attempts and deletions stay on record. No earlier host key is trusted for it: run `record-host-key` with an independently obtained fingerprint before connecting. If it is later destroyed, or recorded as gone, and then listed again, it stops rentals again.

Keeping also keeps what its rental created. Automatic cleanup of that rental ends, so no later rental sends a delete for its new volume. The question and the result name the volume, which keeps billing, with the `destroy-volume` command for it. An unfinished `destroy-volume` of it is cancelled, and the question says so first; if a request was already sent or may have been, it can still take effect, and a later rental asks you to acknowledge that volume. `destroy-volume` starts a new deletion. `forget` cancels no such command. If another ID with the same label is still recorded as gone, that record is removed; if the old ID is listed again it stops rentals.

Adoption is refused while a deletion of the instance is pending; finishing it with `destroy-instance` destroys the instance. It is also refused, with nothing changed, if a saved host-key file cannot be disposed of; the message names the entry. A failure after the first write says what is already done. The instance then still stops rentals, and running the command again finishes it. If only disposing the host key of a replaced record with the same label fails, the instance is already recorded: finish with `compute-ops forget --instance vast:OLD`, naming the ID the message gives.

A healthy recorded instance needs no adoption and is refused.

## Unresolved evidence

When the outcome of a creation or deletion is unknown, the state keeps a record of it instead of guessing. Such a resource may exist and bill.

`forget --rental-attempt` releases an unresolved instance creation attempt after complete listings show no instance with its label; the request may still succeed later and bill. For an instance attempt, the question also lists every instance without a local record, with its ID, label and current rate: one of them may be this attempt's instance under a changed label, so check them in the provider's console first. It refuses to ask, or to release, if the instance list cannot be read completely, and releases nothing if an instance it did not show is listed after you answer. Releasing destroys nothing at that moment, but if the rental created its own new volume, a later rental may delete that volume automatically; the question names it. No error reply to a sent create proves that nothing was created, including one that says the offer is gone. An instance without a label keeps a lookup that found no match unresolved: label or remove the named instances in the Vast console. A damaged or error reply to a create can leave a candidate instance ID: a number saved with the rental attempt but not proven to be this rental's instance. While that instance exists or cannot be read, the rental attempt is not released and a new volume of that rental is not deleted. The number stops counting, without a question, once another rental attempt on record, current or archived, is confirmed with that same instance ID. Otherwise, if the instance shows a different label, shows no label or cannot be read, `forget --rental-attempt` at a terminal can dismiss it. Check the Vast console first: answering yes says that the instance does not belong to this rental, and if that is wrong, an instance that is not tracked may keep billing. Dismissing needs a complete listing without the rental attempt's label, both before the question and after it, in which no instance other than the candidate lacks a label. It releases the rental attempt, keeps the number on record and keeps a new volume of that rental, showing the command that deletes it. If an earlier delete request for that volume may still take effect, it says so. An instance that shows the rental attempt's own label cannot be dismissed, and `rent-instance` never offers to dismiss one. Releasing a rental attempt whose candidate you did not dismiss, with `forget`, `retry` or `quit`, keeps the number with the release. If Vast later lists that instance, whatever its label, it counts as [returned](#returned-instances) and stops rentals, unless another rental attempt on record is confirmed with that ID. A dismissed candidate does not stop rentals by its number. A pending instance deletion is resumed or closed by `destroy-instance`. An API key with restricted permissions can hide resources; if unsure, confirm in the Vast console first. A volume record is forgotten only once the whole volume list omits the volume; Vast is not proven to list every volume, so check the Vast console first.

`forget --rental-attempt` also releases an unresolved volume creation attempt, but on a different basis. Vast is not proven to list every volume, or to return the name sent with every one, so no listing shows that the volume was not created. A later `rent-instance` records the volume if exactly one listed volume has the name, it is on the machine asked for and no other record holds its ID; volumes without a name do not stand in the way of that. The same run then deletes the volume it has just recorded, without asking, as the cleanup of the unfinished rental. Where the create reply named an ID, that ID is saved, unproven, and only that volume is ever taken. No automatic step ever takes the volume to be absent; only your answer at a terminal releases it. The volume may still exist, or appear later, and bill.

The command reads the whole volume list before it asks, and again after you answer. It refuses to ask, or to release, if:

- the list cannot be read completely;
- a listed volume has exactly the attempt's label as any of its names. Inspect it, and remove it with `destroy-volume` only if you mean to. A similar name is never taken to be a match;
- a saved volume ID of the attempt, not proven to be its own, is listed. It cannot be dismissed, so the attempt stays unresolved, and rentals stay blocked, for as long as that volume is listed.

The question lists every listed volume without a local record, with its ID and names. One of them may be this request's volume; others may be your own. Check them in the Vast console before you agree. It releases nothing if a volume it did not show is listed after you answer. Releasing sends only reads and destroys nothing. If a volume with the exact label appears later, `status` and `reconcile` report it as `late_resource`.

Before you `forget` anything, and above all before `forget --instance --force`:

1. Check the account in the Vast console, and stop unwanted spending there. A restricted API key can hide resources, so confirm there if unsure.
2. Keep the state directory and its backups. Do not edit records by hand.
3. Remember that changing something in the console does not update local records.

## Troubleshooting without changing state

| Message or situation | What to do |
| --- | --- |
| `State directory ... is busy` | Wait for the other command, then retry |
| `Cannot guard ...` or `Cannot lock ...` | Do not assume another command holds a lock. Check access to the state directory, keep its contents as they are and read the rest of the message |
| `Interrupted publication at ...` | Keep the directory untouched. No command of this command line repairs it |
| `Could not check for old operation lock files` or `Could not remove old operation lock files` | A warning only: the command goes on. Before a new rental or delete is recorded, the program removes the lock files in `active/operations/` which finished work no longer needs. The warning says why it could not, naming each such file it had to keep, and the next rental or delete tries again. No action is needed unless the warning repeats |
| Missing or lost installation | Check that `state_dir` is right and the storage is mounted before considering a restore |
| `status` or `reconcile` exits 1 with no report | Read the message. With no state at `state_dir` this is expected; use the Vast console |
| Report exits 3 | Treat the report as incomplete, and use the Vast console |
| A message says a saved record is missing, damaged (`cannot be read`) or does not fit together | The change it was making was not saved. A delete authorised before the damage can still be sent by a later rental or cleanup, which then stops with the same message. Check the resource in the Vast console and destroy it there if it is not needed. Where an instance's records contradict each other, [`forget --instance ID --force`](#forcing-a-forget) then discards them. Otherwise keep the state directory as it is. A damaged saved price alone is covered in the next row |
| `unknown (the saved price is damaged)`, or `A saved price of … is damaged` | A saved price cannot be read: the monthly or hourly price of a bought volume, or the hourly or traffic rate accepted for an instance. For an instance, see [damaged instance prices](#damaged-instance-prices). For a volume, commands go on without it, never put a current price in its place and leave the saved value as it is. Reports give no monthly projection from a damaged monthly price, and a total over other volumes is marked partial; in JSON the price is null and `damaged` names it. Check the volume's price in the Vast console. `restore-state --from` refuses a backup which itself holds a damaged price. In the current state, that of a bought and recorded volume only raises a question about state which was not fully read, which you can accept. The restore is refused where an unresolved volume creation has the damage (the message names `forget --rental-attempt`), or where an unresolved or unseen instance creation bought that volume. `restore-state --resume` shows the price as unknown |

`compute-ops status`, `reconcile`, `setup-check` and `blacklist list` are read-only. `setup-check` also reports, on its `state directory` line, whether an existing state database opens or new records could be created; see [checking the setup](setup.md#checking-the-setup). `backup-state` writes only a new backup, creating `backups/` if needed.

## Damaged instance prices

The hourly, inbound and outbound rates accepted for an instance are saved with its rental. If one of them can no longer be read, only that rate is unknown. `destroy-instance`, `destroy-volume`, `forget`, `adopt`, `status`, `reconcile`, cleanup after a failed rental and `restore-state --resume` go on, and show `unknown (the saved price is damaged)`. No current price is put in its place and the saved value is left as it is. An unknown rate is never counted as zero, so no estimate is made from it. In `status --json` and `reconcile --json` the rate is null and `terms.damaged` names it (`hourly_rate`, `inbound_rate`, `outbound_rate`). The `status` table and the warning of `destroy-instance` show only the hourly rate, so damage to a traffic rate alone is seen in the JSON output, where `adopt` shows accepted terms and in `restore-state --resume`.

A rate which is not valid UTF-8 text is not handled this way: commands which read it still fail. `restore-state --from` refuses a backup which itself holds a damaged instance rate.

`rent-instance` refuses before it searches for an offer while an instance which is recorded and not proven gone, or a creation which is still unresolved, has such a rate. Deletions and cleanup of earlier rentals still run first. The refusal says `A saved price of instance ID is damaged, so nothing new is rented`: check the instance in the Vast console and, if you no longer need it, run `destroy-instance ID`; once Vast no longer lists it, `forget --instance ID` drops its record. Renting then works again. An unresolved creation normally stops the rental earlier, with the usual `An earlier creation is unresolved and may bill; resolve it first` and the `forget --rental-attempt` command, which does not mention the price. Any other damaged field of the same record is still refused as described above.

## Restoring

**Warning: do not restore to try something out.** The restored state enters recovery, and new rentals stay blocked until it completes. If the current state can still be backed up, back it up first.

`restore-state` takes exactly one of `--from PATH` or `--resume`, once. It reads only `state_dir` and provider access from the configuration, and changes nothing at a provider.

`--from` installs a backup after you confirm at a terminal. It replaces only the active state; backups and other entries are kept. The machine blacklist is part of the active state and becomes the backup's: entries added since the backup are gone, and entries removed since then come back. It does not undo anything done at the provider. Further questions can follow: about state that could not be read, a change of account, or discarding an incomplete recovery.

**The backup's account is not checked before installation when there is no existing state, or when the current state is lost or its account cannot be read.** Verify independently that it is the backup you intend and that it belongs to the intended account. The recovery which follows compares the backup's account with your API key.

```sh
compute-ops restore-state --from /srv/backups/compute-ops-example
```

A restore is refused, among other reasons, when:

- the backup belongs to a different account than the current state, and the configured API key does not prove to belong to that account;
- it would forget an unresolved creation or an uncertain volume deletion. `forget --rental-attempt` releases an unresolved creation, of an instance or a volume, as described under [unresolved evidence](#unresolved-evidence). A volume may still be billing, so check the Vast console. If the record of an unresolved creation or an unseen instance cannot be read, no backup is accepted. When the creation's own record cannot be read, no command releases it, so check the Vast console. An unresolved creation of which only a saved price is damaged, of an instance or a volume, is still released by `forget --rental-attempt`: check the Vast console, run that command, then restore again. A never-seen instance of which only a saved price of its creation is damaged is still removed by `destroy-instance`, after which restore again. If it was forgotten, that works, or `adopt --instance` keeps it, only while Vast lists it; while Vast does not list it, no command ends this and no backup is accepted;
- it would lose an unseen instance, or change its ID, label or volume link. A backup taken before the sighting of an instance is accepted if it holds the same record, and the restored state then treats the instance as unseen again;
- it would lose a [forgotten](#forgetting-an-unseen-instance) instance that was never seen. The backup must hold that rental attempt with its ID and label: still recorded, already forgotten or recorded as gone, also after archiving. The message names the instance and says that it was forgotten. If Vast lists it, `adopt --instance` or `destroy-instance` records it as seen, after which it no longer limits which backup can be restored. If Vast does not list it, this state accepts only a backup that holds the attempt. Current state that has an older schema, is damaged or is lost cannot be compared, and can be replaced after a separate acknowledgement;
- the backup is unsafe or incompatible, or the state directory is busy.

### Older backups

A backup with an older schema version cannot be restored by this release and is never converted. The refusal names its version and the supported one. To use it, restore it with the release that wrote it, or another one that reads its version. A backup with a newer schema version needs a newer release.

Restoring over state with an older schema cannot check which unresolved creations or unseen instances would be lost, and asks you to accept that. Check the Vast console first.

| Exit | Meaning |
| --- | --- |
| 0 | Recovery complete |
| 1 | Refused, declined, nothing to resume, or installation uncertain |
| 2 | Invalid usage |
| 5 | Installed, and recovery is still active |

### After a restore

Read the output and act on what it reports.

- **An unseen instance blocks recovery.** The message names its ID and label. It may still be billing, so check the Vast console.
  - If Vast lists it, keep it with `adopt --instance` or remove it with `destroy-instance`.
  - If Vast does not list it, recovery stays blocked while it is pending. `destroy-instance` can still send its delete. `forget --instance` clears the blocker, but does not prove that the instance is gone.
  - If its saved records contradict each other, the output sends you to the Vast console first, then to [`forget --instance ID --force`](#forcing-a-forget).
- **Recovery is active (exit 5).** The backup is installed; do not install it again. Advance consent is not accepted for destroying while it is pending. `forget` needs an answer at a terminal meanwhile.
- **A saved record is damaged (exit 5).** The message says that resuming will stop at the same record, and shows no command to run next. The restored state stays installed and new rentals stay blocked. Check the Vast console for resources that may be billing.
- **Installation is uncertain.** Do not assume the old state is still in place. Keep the whole state directory and inspect the path the message names. The message also suggests `--resume`; that only reassesses a pending recovery and does not finish or repair an installation. If an interrupted publication is reported, stop and keep the directory as it is.
- **A superseded tree was not removed.** Leave that tree in place. While it is there, other commands refuse the state with `Interrupted publication at ...`, `restore-state --resume` cannot complete the recovery, and no command removes it. Check the Vast console for resources that may be billing.

Only when a recovery is pending, and you want it assessed again:

```sh
compute-ops restore-state --resume
```

It never installs anything, and exits 1 if there is nothing to resume.
