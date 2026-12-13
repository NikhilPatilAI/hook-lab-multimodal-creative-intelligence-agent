"""The creator dictionary for caption review, one per workspace, in Postgres."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import Engine, delete, insert, select

from hooklab_core.captions import Term, normalize_terms
from hooklab_core.db.tables import caption_terms


def load_terms(engine: Engine, workspace_id: uuid.UUID) -> list[Term]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(caption_terms.c.heard, caption_terms.c.write)
            .where(caption_terms.c.workspace_id == workspace_id)
            .order_by(caption_terms.c.heard)
        ).all()
    return [Term(heard=row.heard, write=row.write) for row in rows]


def save_terms(engine: Engine, workspace_id: uuid.UUID, terms: Sequence[Term]) -> list[Term]:
    """Replace the workspace's dictionary with ``terms`` (cleaned), in one transaction."""
    clean = normalize_terms(terms)
    with engine.begin() as conn:
        conn.execute(delete(caption_terms).where(caption_terms.c.workspace_id == workspace_id))
        if clean:
            conn.execute(
                insert(caption_terms),
                [{"workspace_id": workspace_id, "heard": t.heard, "write": t.write} for t in clean],
            )
    return sorted(clean, key=lambda t: t.heard)
