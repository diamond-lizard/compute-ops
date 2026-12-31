#!/usr/bin/env python3
# Imported for the fixed queries over instances no provider read has shown.
"""An unseen instance is confirmed, not proven gone, unsighted and still recorded."""

from typing import Final

_RECORDED: Final = (
    "SELECT attempt_id FROM attempt AS a WHERE kind = 'instance' "
    "AND status = 'confirmed' AND gone_at IS NULL "
)
_NEVER_SHOWN: Final = (
    "SELECT attempt_id FROM attempt AS a WHERE kind = 'instance' "
    "AND status = 'confirmed' AND gone_at IS NULL "
    "AND NOT EXISTS (SELECT 1 FROM instance_sighting AS s "
    "WHERE s.attempt_id = a.attempt_id) "
)
# Only an operator's forget removes the record of an instance never proven gone:
# a confirmed instance attempt ``a``, not gone and without this, was forgotten.
_HAS_RECORD: Final = (
    "EXISTS (SELECT 1 FROM resource AS s WHERE s.attempt_id = a.attempt_id)"
)
_KEPT: Final = "AND " + _HAS_RECORD + " "
_OLDEST: Final = "ORDER BY created_at, attempt_id"
# Whether the instance's attempt attached a volume made for it.
FRESH_VOLUME: Final = (
    "SELECT 1 FROM instance_terms WHERE attempt_id = ? AND fresh_attempt_id IS NOT NULL"
)
# Every created instance not proven gone, forgotten ones included.
CREATED: Final = _RECORDED + _OLDEST
# Never seen, forgotten ones included: replacing state must not lose one.
UNSHOWN: Final = _NEVER_SHOWN + _OLDEST
# Shared with callers that stream the rows and must keep a prefix on failure.
UNSEEN: Final = _NEVER_SHOWN + _KEPT + _OLDEST
ONE_UNSEEN: Final = _NEVER_SHOWN + _KEPT + "AND provider = ? AND result_id = ?"
_ORIGIN_COLUMNS: Final = (
    "SELECT a.kind, a.attempt_id, a.label, a.provider, a.result_id, a.gone_at, "
    "d.outcome, a.kind = 'instance' AND EXISTS (SELECT 1 FROM deletion AS x "
    "JOIN delete_try AS t USING (delete_id) WHERE x.provider = a.provider "
    "AND x.kind = a.kind AND x.native_id = a.result_id "
    "AND x.resolved_at IS NULL AND t.reason_code = 'deleted'), "
    "COALESCE(a.candidate_id, v.named_id), a.kind = 'instance' "
    "AND a.status = 'confirmed' "
    "AND a.gone_at IS NULL AND NOT "
)
_ORIGIN_ROWS: Final = (
    " FROM attempt a LEFT JOIN deletion d USING (op_id, kind) "
    "LEFT JOIN volume_terms v ON v.attempt_id = a.attempt_id "
    "WHERE a.op_id = ? AND a.status IN ('confirmed', 'unconfirmed', 'unclear')"
)
# The creations of one rental, the last column saying whether one was forgotten.
ORIGINS: Final = _ORIGIN_COLUMNS + _HAS_RECORD + _ORIGIN_ROWS
_UNREADY: Final = (
    "SELECT a.attempt_id FROM attempt a JOIN rental r USING (op_id) "
    "WHERE a.kind = 'instance' AND a.status = 'confirmed' AND a.gone_at IS NULL "
    "AND r.retained_at IS NULL "
)
# A forgotten instance keeps its attempt but no record to retain.
AWAITING_RETENTION: Final = _UNREADY + _KEPT
# Forgotten instances included: their volumes may still be in use.
NEVER_SHOWN: Final = _NEVER_SHOWN + "AND provider = ? " + _OLDEST
