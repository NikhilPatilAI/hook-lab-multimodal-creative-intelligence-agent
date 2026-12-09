# worker

Python workers that pull jobs from the Postgres queue (`SELECT ... FOR UPDATE SKIP LOCKED`) with retries, exponential backoff, a dead-letter state, a stuck-job reaper and graceful shutdown. Lands in M4.
