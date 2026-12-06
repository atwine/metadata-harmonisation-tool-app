# Audit trail

Every mapping save is appended to the SQLite database (`db/app.db`, `audit_log` table) with:
- Timestamp, operator name, study, variable
- Before/after state
- SHA-256 hash of transformation instructions

AfPO lookups that don't match any ontology term are logged to the same database's
`afpo_gaps` table (timestamp, study, variable, value, whether it's been submitted to
GitHub yet). Duplicate submissions are guarded two ways: a local flag (this table) for
what this installation has already filed, and a live GitHub issue search — the real
cross-installation check, since every installation points at the same shared AfPO repo —
before a new submission is allowed. If that local flag is ever wrong (e.g. a submission
that never actually reached GitHub), Map Studies has a "Not there? Re-check" action that
live-checks GitHub and clears the flag only once it confirms no matching issue exists.
See [docker.md](docker.md) for how the AfPO ontology itself stays up to date.
