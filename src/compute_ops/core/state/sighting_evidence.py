#!/usr/bin/env python3
# Fill the sighting records from version 1 rows that prove a provider read.
"""Each source was only ever written after the provider returned that instance.

A record found by label, a started host-key bootstrap (its endpoint came from
the instance's own record), a recorded or pending host key, an instance delete
instruction (issued against a live read) and a rental retained from a live
match, which also covers every restored record made by retention. A create
reply, and a match adopted during the create wait, left no such trace.
"""

from typing import Final

# A temporary view holds the sources while both kinds of row are copied.
_EVIDENCE: Final = """
CREATE TEMP VIEW sighting_evidence AS
WITH attempts AS (
    SELECT attempt_id, op_id, provider, kind, status, result_id FROM attempt
    UNION ALL
    SELECT attempt_id, op_id, provider, kind, status, result_id FROM history_attempt
), deletions AS (
    SELECT provider, kind, native_id, authorized_at FROM deletion
    UNION ALL
    SELECT provider, kind, native_id, authorized_at FROM history_deletion
), evidence (attempt_id, at) AS (
    SELECT attempt_id, recorded_at FROM resource
        WHERE provenance = 'recovered'
    UNION ALL
    SELECT attempt_id, bootstrap_started_at FROM readiness
        WHERE bootstrap_started_at IS NOT NULL
    UNION ALL
    SELECT attempt_id, bootstrap_started_at FROM history_readiness
        WHERE bootstrap_started_at IS NOT NULL
    UNION ALL
    SELECT r.attempt_id, k.recorded_at FROM host_key k JOIN resource r USING (slot)
    UNION ALL
    SELECT r.attempt_id, w.started_at FROM pin_write w JOIN resource r USING (slot)
    UNION ALL
    SELECT a.attempt_id, d.authorized_at FROM deletions d JOIN attempts a
        ON a.provider = d.provider AND a.kind = d.kind AND a.result_id = d.native_id
    UNION ALL
    SELECT a.attempt_id, t.retained_at FROM rental t JOIN attempts a USING (op_id)
        WHERE t.retained_at IS NOT NULL
    UNION ALL
    SELECT a.attempt_id, t.retained_at FROM history_rental t
        JOIN attempts a USING (op_id) WHERE t.retained_at IS NOT NULL
)
SELECT attempt_id, at FROM evidence
"""

# A sighting lives beside its attempt: current rows and archived rows apart.
COPIES: Final = (
    _EVIDENCE,
    (
        "INSERT INTO instance_sighting (attempt_id, seen_at) "
        "SELECT a.attempt_id, min(e.at) FROM sighting_evidence e "
        "JOIN attempt a USING (attempt_id) "
        "WHERE a.kind = 'instance' AND a.status = 'confirmed' GROUP BY a.attempt_id"
    ),
    (
        "INSERT INTO history_instance_sighting (attempt_id, seen_at) "
        "SELECT a.attempt_id, min(e.at) FROM sighting_evidence e "
        "JOIN history_attempt a USING (attempt_id) "
        "WHERE a.kind = 'instance' AND a.status = 'confirmed' GROUP BY a.attempt_id"
    ),
    "DROP VIEW temp.sighting_evidence",
)
