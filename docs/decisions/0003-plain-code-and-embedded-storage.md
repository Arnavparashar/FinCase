# 0003: Plain code for triage, embedded storage

**Status:** accepted

**Decision.** Triage is a function, not an agent. Cases and the audit log are in SQLite,
similar-case search is a numpy scan, and there is no Postgres or vector database.

**Why.** Grouping by card and time and ranking by expected loss are fully specified, so a
model would add cost and variation. The data and the single user are small.

**Consequences.** A multi-user deployment would need a server database and authentication.
