-- Runs once when the local Compose volume is created.
-- Alembic migrations (M4) also create these, so Azure Flexible Server needs no init scripts.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
