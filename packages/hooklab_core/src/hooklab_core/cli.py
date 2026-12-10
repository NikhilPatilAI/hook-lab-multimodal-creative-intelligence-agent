"""The ``hooklab`` command line."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

import typer

from hooklab_core import __version__

app = typer.Typer(
    name="hooklab",
    help="Hook Lab: know whether your first 5 seconds will hold viewers, before you post.",
    no_args_is_help=True,
    add_completion=False,
)

SCHEMA_PATH = Path("docs/schemas/timeline.schema.json")
FIXTURES_DIR = Path("tests/fixtures/generated")


def _utf8_streams() -> None:
    """Hindi text and rupee signs must print on Windows consoles too."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


@app.callback()
def main() -> None:
    """Hook Lab command line."""


@app.command()
def version() -> None:
    """Print the Hook Lab version."""
    typer.echo(__version__)


@app.command()
def perceive(
    video: Annotated[Path, typer.Argument(help="Video file (.mp4, .mov, .m4v, .webm, .mkv).")],
    out: Annotated[
        Path | None, typer.Option("--out", "-o", help="Write the timeline here instead of stdout.")
    ] = None,
    no_cache: Annotated[bool, typer.Option("--no-cache", help="Recompute every stage.")] = False,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="No progress lines on stderr.")
    ] = False,
) -> None:
    """Print the perception timeline (timeline.json) of one video."""
    from hooklab_core.media.validate import UploadRejected
    from hooklab_core.perception.pipeline import PerceptionError
    from hooklab_core.perception.pipeline import perceive as run_perceive

    _utf8_streams()

    def progress(stage: str, status: str) -> None:
        if not quiet:
            typer.echo(f"[{stage}] {status}", err=True)

    try:
        timeline = run_perceive(video, progress=progress, **({"cache": None} if no_cache else {}))
    except UploadRejected as exc:
        typer.echo(f"rejected ({exc.code}): {exc}", err=True)
        raise typer.Exit(2) from exc
    except PerceptionError as exc:
        typer.echo(f"perception failed: {exc}", err=True)
        raise typer.Exit(1) from exc
    text = timeline.model_dump_json(indent=2)
    if out is None:
        typer.echo(text)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8", newline="\n")
        typer.echo(f"wrote {out}", err=True)


@app.command()
def schema(
    write: Annotated[
        bool, typer.Option("--write", help="Write the schema file instead of printing it.")
    ] = False,
    path: Annotated[
        Path, typer.Option("--path", help="Where --write puts the schema.")
    ] = SCHEMA_PATH,
) -> None:
    """Print (or write) the JSON Schema of timeline.json."""
    from hooklab_core.perception.assemble import timeline_json_schema

    _utf8_streams()
    text = json.dumps(timeline_json_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        typer.echo(f"wrote {path}", err=True)
    else:
        typer.echo(text, nl=False)


@app.command()
def fixtures(
    out: Annotated[Path, typer.Option("--out", help="Output folder (gitignored).")] = FIXTURES_DIR,
    force: Annotated[
        bool, typer.Option("--force", help="Render again even if up to date.")
    ] = False,
    no_tts: Annotated[
        bool, typer.Option("--no-tts", help="Skip Piper speech (silent where speech would be).")
    ] = False,
) -> None:
    """Render the synthetic test videos (FFmpeg plus offline Piper TTS) and their manifest."""
    from hooklab_core.config import get_settings
    from hooklab_core.synth.fixtures import build_fixtures
    from hooklab_core.synth.tts import PiperTts, TtsUnavailable, piper_available

    _utf8_streams()
    settings = get_settings()
    tts = None
    if not no_tts:
        if piper_available():
            tts = PiperTts(settings.cache_dir, allow_download=settings.allow_model_downloads)
        else:
            typer.echo(
                "piper-tts is not installed; rendering without speech "
                "(install hooklab-core[synth]).",
                err=True,
            )
    try:
        manifest = build_fixtures(out, tts=tts, force=force)
    except TtsUnavailable as exc:
        typer.echo(f"TTS failed: {exc}", err=True)
        raise typer.Exit(1) from exc
    for f in manifest.fixtures:
        typer.echo(f"{f.name:<16} {f.duration_s:>5.1f} s  {f.width}x{f.height}  {out / f.file}")


db_app = typer.Typer(help="Database migrations (needs HOOKLAB_DATABASE_URL).", no_args_is_help=True)
app.add_typer(db_app, name="db")


@db_app.command("upgrade")
def db_upgrade(
    revision: Annotated[str, typer.Argument(help="Target revision.")] = "head",
) -> None:
    """Apply database migrations up to REVISION."""
    from hooklab_core.config import get_settings
    from hooklab_core.db.engine import make_engine
    from hooklab_core.db.migrate import current_revision, upgrade

    url = get_settings().database_url
    if url is None:
        typer.echo("HOOKLAB_DATABASE_URL is not set.", err=True)
        raise typer.Exit(2)
    engine = make_engine(url.get_secret_value())
    try:
        upgrade(engine, revision)
        typer.echo(f"database at revision {current_revision(engine)}")
    finally:
        engine.dispose()


library_app = typer.Typer(
    help="The reference hook library (needs HOOKLAB_DATABASE_URL).", no_args_is_help=True
)
app.add_typer(library_app, name="library")


@library_app.command("ingest")
def library_ingest(
    path: Annotated[Path, typer.Argument(help="JSON Lines file of labelled library items.")],
    embed: Annotated[bool, typer.Option(help="Embed hook text for meaning search.")] = True,
) -> None:
    """Load labelled items into the library (insert or update), then refresh percentiles."""
    from hooklab_core.config import get_settings
    from hooklab_core.db.engine import make_engine
    from hooklab_core.retrieval.embed import load_embedder
    from hooklab_core.retrieval.search import LibraryFileError, ingest, read_items

    try:
        items = read_items(path)
    except (LibraryFileError, OSError) as exc:
        typer.echo(f"not loaded: {exc}", err=True)
        raise typer.Exit(2) from exc
    settings = get_settings()
    if settings.database_url is None:
        typer.echo("HOOKLAB_DATABASE_URL is not set.", err=True)
        raise typer.Exit(2)
    embedder = load_embedder(settings) if embed else None
    if embed and embedder is None:
        typer.echo("the embedding model is unavailable: loading for word search only", err=True)
    engine = make_engine(settings.database_url.get_secret_value())
    try:
        with engine.begin() as conn:
            count = ingest(conn, items, embedder)
        typer.echo(f"loaded {count} items")
    finally:
        engine.dispose()


@library_app.command("stats")
def library_stats() -> None:
    """Item counts per source and split."""
    from sqlalchemy import text

    from hooklab_core.config import get_settings
    from hooklab_core.db.engine import make_engine

    url = get_settings().database_url
    if url is None:
        typer.echo("HOOKLAB_DATABASE_URL is not set.", err=True)
        raise typer.Exit(2)
    engine = make_engine(url.get_secret_value())
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT source, split, count(*), count(embedding) FROM hook_library "
                    "GROUP BY source, split ORDER BY source, split"
                )
            ).all()
    finally:
        engine.dispose()
    if not rows:
        typer.echo("the library is empty")
    for source, split, count, embedded in rows:
        typer.echo(f"{source} {split}: {count} items, {embedded} embedded")
