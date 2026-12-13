"""Reading back the local record of runs, and discarding one when asked.

The records exist so that a run can be talked about without reconnecting to the
instance to remember what it was: what it was asked to produce, when it went
out, and which instance it went to. Listing them is how an operator finds a run
whose identifier they never wrote down, and asking about the most recent one is
how they avoid needing an identifier at all in the ordinary case.

Deleting one removes local bookkeeping and nothing else: no vast.ai resource is
touched, and nothing on the instance is either. Deleting the record of a run
that is not known to have finished is allowed but reported, because the record
is exactly what would have been needed to find out what happened to it.
"""

from pathlib import Path

from vast_engine.record_store import delete_record, list_records, read_record
from vast_engine.run_errors import NoRunsRecordedError, UnknownRunError
from vast_engine.run_outcomes import RunOutcome
from vast_engine.state_records import RunRecord

FINISHED = frozenset({RunOutcome.SUCCEEDED, RunOutcome.FAILED})


def list_runs(state_dir: Path) -> list[RunRecord]:
    """Return every recorded run for one workflow, most recent first."""
    recorded = list_records(state_dir, RunRecord)
    return sorted(recorded, key=lambda record: record.launched_at, reverse=True)


def get_run(state_dir: Path, run_id: str) -> RunRecord:
    """Return one run's whole record, insisting that there is one."""
    record = read_record(state_dir, RunRecord, run_id)
    if record is None:
        raise UnknownRunError(run_id)
    return record


def latest_run(state_dir: Path) -> RunRecord:
    """Return the most recently launched run of one workflow."""
    recorded = list_runs(state_dir)
    if not recorded:
        raise NoRunsRecordedError
    return recorded[0]


def resolve_run(state_dir: Path, run_id: str | None) -> RunRecord:
    """Return the run named, or the most recent one when none is named."""
    if run_id is None:
        return latest_run(state_dir)
    return get_run(state_dir, run_id)


def describe_run(record: RunRecord) -> str:
    """Return one line telling one recorded run apart from another."""
    return (
        f"{record.run_id}  launched {record.launched_at}  "
        f"instance {record.instance_vast_id}  {describe_request(record)}"
    )


def describe_request(record: RunRecord) -> str:
    """Return what a run was asked to produce, as one readable phrase."""
    asked = record.requested
    if not asked:
        return "nothing recorded of what it was asked to produce"
    return ", ".join(f"{name}={asked[name]}" for name in sorted(asked))


def delete_run(
    state_dir: Path,
    run_id: str,
    outcome: RunOutcome | None = None,
) -> str | None:
    """Delete one run's local record, returning a warning where one is due.

    The outcome is the caller's most recent knowledge of the run, and is used
    only to decide whether discarding the record is worth remarking on.
    """
    get_run(state_dir, run_id)
    delete_record(state_dir, RunRecord, run_id)
    return deletion_warning(run_id, outcome)


def deletion_warning(run_id: str, outcome: RunOutcome | None) -> str | None:
    """Return what should be said about discarding this particular record."""
    if outcome in FINISHED:
        return None
    return (
        f"run {run_id} was not known to have finished, and its record is now "
        f"gone: what it was asked to produce is no longer written down anywhere"
    )
