"""The Prediction Ledger (F6): link a report made before posting to the Short as posted, then
compare the prediction with what YouTube measured.

* Google sign in: authorization code with PKCE; the ``state`` is stored hashed, bound to the
  user and workspace, valid ``STATE_TTL`` and used once. Tokens are sealed with AES-GCM
  (:mod:`hooklab_core.crypto`) with the workspace id as associated data.
* The observed number is the watch ratio at 5 s from YouTube Analytics. Without Google, public
  counts come from monid's free endpoint for the creator's own handle (ADR 0015).
* Only entries whose report was created before the Short was published count in calibration.
"""

from __future__ import annotations

import contextlib
import hashlib
import re
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

from sqlalchemy import Engine, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from hooklab_core.crypto import TokenBox, TokenBoxError
from hooklab_core.db.tables import (
    ledger_entries,
    ledger_handles,
    oauth_states,
    reports,
    youtube_connections,
)
from hooklab_core.ledger.calibration import Calibration, Point, calibrate, half_width, posts_needed
from hooklab_core.ledger.google import SCOPES, GoogleClient, GoogleConfig, GoogleError, pkce_pair
from hooklab_core.ledger.http import Transport, urllib_transport
from hooklab_core.ledger.monid import MonidClient, MonidError
from hooklab_core.ledger.outliers import OwnOutliers, Post, own_outliers
from hooklab_core.ledger.retention import HOOK_SECONDS, watch_ratio_at

STATE_TTL: Final = timedelta(minutes=10)
EXPIRY_SLACK: Final = timedelta(seconds=60)
MAX_ENTRIES: Final = 50
SUGGEST_LENGTH_S: Final = 1.5
_HANDLE = re.compile(r"^(@[A-Za-z0-9._-]{3,30}|UC[A-Za-z0-9_-]{22})$")

RetentionStatus = Literal[
    "pending", "ok", "not_enough_views", "too_short", "not_connected", "error"
]


class LedgerError(RuntimeError):
    """A sign in or outside call failed; the message is safe to show."""


class LedgerUnavailable(LedgerError):
    """Google sign in is not set up on this server (no OAuth client or no token key)."""


@dataclass(frozen=True, slots=True)
class LedgerConfig:
    redirect_uri: str
    google_client_id: str | None = None
    google_client_secret: str | None = None
    token_key: str | None = None
    monid_api_key: str | None = None
    google_auth_url: str = "https://accounts.google.com/o/oauth2/v2/auth"
    google_token_url: str = "https://oauth2.googleapis.com/token"  # noqa: S105
    google_revoke_url: str = "https://oauth2.googleapis.com/revoke"
    youtube_data_url: str = "https://www.googleapis.com/youtube/v3"
    youtube_analytics_url: str = "https://youtubeanalytics.googleapis.com/v2"
    monid_url: str = "https://api.monid.ai"


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    channel_id: str
    channel_title: str
    connected_at: datetime


@dataclass(frozen=True, slots=True)
class LedgerStatus:
    google_ready: bool
    google_reason: str | None
    monid_ready: bool
    connection: ConnectionInfo | None
    handle: str | None


@dataclass(frozen=True, slots=True)
class ShortItem:
    video_id: str
    title: str
    published_at: datetime | None
    duration_s: float | None
    views: int | None
    likes: int | None
    comments: int | None
    linked_entry: uuid.UUID | None
    suggested_reports: list[uuid.UUID] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ShortsListing:
    source: Literal["youtube", "monid", "none"]
    shorts: list[ShortItem]
    note: str | None = None


@dataclass(frozen=True, slots=True)
class Entry:
    id: uuid.UUID
    report_id: uuid.UUID
    youtube_video_id: str
    title: str
    published_at: datetime
    duration_s: float
    predicted_rank: float | None
    predicted_low: float | None
    predicted_high: float | None
    model_version: str | None
    pre_registered: bool
    retention_status: RetentionStatus
    watch_ratio_5s: float | None
    relative_retention_5s: float | None
    views: int | None
    likes: int | None
    comments: int | None
    counts_source: str | None
    fetched_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class LedgerCalibration:
    retention: Calibration
    views: Calibration
    half_width: float | None
    posts_for_0_2: int
    excluded_after_posting: int


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _entry(row: Any) -> Entry:
    return Entry(
        id=row.id,
        report_id=row.report_id,
        youtube_video_id=row.youtube_video_id,
        title=row.title,
        published_at=row.published_at,
        duration_s=row.duration_s,
        predicted_rank=row.predicted_rank,
        predicted_low=row.predicted_low,
        predicted_high=row.predicted_high,
        model_version=row.model_version,
        pre_registered=row.pre_registered,
        retention_status=row.retention_status,
        watch_ratio_5s=row.watch_ratio_5s,
        relative_retention_5s=row.relative_retention_5s,
        views=row.views,
        likes=row.likes,
        comments=row.comments,
        counts_source=row.counts_source,
        fetched_at=row.fetched_at,
        created_at=row.created_at,
    )


@dataclass(frozen=True, slots=True)
class _Prediction:
    report_id: uuid.UUID
    created_at: datetime
    duration_s: float
    value: float | None
    low: float | None
    high: float | None
    model_version: str | None


def _prediction(row: Any) -> _Prediction:
    payload = row.payload or {}
    score = payload.get("score") or {}
    value = score.get("percentile")
    if value is None:
        value = score.get("hold_rate_5s")
    interval = score.get("interval_90") or [None, None]
    duration = float(((payload.get("timeline") or {}).get("video") or {}).get("duration_s") or 0)
    ok = score.get("status") == "ok" and value is not None
    return _Prediction(
        row.id,
        row.created_at,
        duration,
        float(value) if ok and value is not None else None,
        float(interval[0]) if ok and interval[0] is not None else None,
        float(interval[1]) if ok and interval[1] is not None else None,
        score.get("model_version"),
    )


@dataclass(frozen=True, slots=True)
class _Video:
    video_id: str
    title: str
    published_at: datetime | None
    duration_s: float | None
    views: int | None
    likes: int | None
    comments: int | None


class LedgerService:
    def __init__(
        self,
        engine: Engine,
        config: LedgerConfig,
        *,
        transport: Transport = urllib_transport,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.engine = engine
        self.config = config
        self._clock = clock
        self._box: TokenBox | None = None
        self._box_error: str | None = None
        if config.token_key:
            try:
                self._box = TokenBox.from_key(config.token_key)
            except TokenBoxError as exc:
                self._box_error = str(exc)
        self._google = (
            GoogleClient(
                GoogleConfig(
                    client_id=config.google_client_id,
                    client_secret=config.google_client_secret,
                    redirect_uri=config.redirect_uri,
                    auth_url=config.google_auth_url,
                    token_url=config.google_token_url,
                    revoke_url=config.google_revoke_url,
                    data_url=config.youtube_data_url,
                    analytics_url=config.youtube_analytics_url,
                ),
                transport,
            )
            if config.google_client_id and config.google_client_secret
            else None
        )
        self._monid = (
            MonidClient(config.monid_api_key, transport, base_url=config.monid_url)
            if config.monid_api_key
            else None
        )

    # Status and sign in.

    def _google_reason(self) -> str | None:
        if self._google is None:
            return "Google sign in is not set up on this server (no Google OAuth client)."
        if self._box is None:
            return (
                self._box_error
                or "Google sign in needs a token key to seal tokens (HOOKLAB_TOKEN_KEY)."
            )
        return None

    def _connection_row(self, ws: uuid.UUID) -> Any:
        with self.engine.connect() as conn:
            return conn.execute(
                select(youtube_connections).where(youtube_connections.c.workspace_id == ws)
            ).first()

    def status(self, ws: uuid.UUID) -> LedgerStatus:
        row = self._connection_row(ws)
        with self.engine.connect() as conn:
            handle = conn.execute(
                select(ledger_handles.c.handle).where(ledger_handles.c.workspace_id == ws)
            ).scalar_one_or_none()
        reason = self._google_reason()
        return LedgerStatus(
            google_ready=reason is None,
            google_reason=reason,
            monid_ready=self._monid is not None,
            connection=(
                ConnectionInfo(row.channel_id, row.channel_title, row.created_at) if row else None
            ),
            handle=handle,
        )

    def _ready(self) -> tuple[GoogleClient, TokenBox]:
        reason = self._google_reason()
        if reason is not None or self._google is None or self._box is None:
            raise LedgerUnavailable(reason or "Google sign in is not set up.")
        return self._google, self._box

    def start_connect(self, user_id: uuid.UUID, ws: uuid.UUID) -> str:
        google, box = self._ready()
        state = secrets.token_urlsafe(32)
        verifier, challenge = pkce_pair()
        with self.engine.begin() as conn:
            conn.execute(delete(oauth_states).where(oauth_states.c.expires_at < self._clock()))
            conn.execute(
                insert(oauth_states).values(
                    state_hash=_hash(state),
                    workspace_id=ws,
                    user_id=user_id,
                    verifier_sealed=box.seal(verifier, aad=f"state:{ws}"),
                    expires_at=self._clock() + STATE_TTL,
                )
            )
        return google.authorize_url(state=state, code_challenge=challenge)

    def finish_connect(
        self, user_id: uuid.UUID, ws: uuid.UUID, *, state: str, code: str
    ) -> ConnectionInfo:
        google, box = self._ready()
        with self.engine.begin() as conn:
            row = conn.execute(
                delete(oauth_states)
                .where(oauth_states.c.state_hash == _hash(state))
                .returning(*oauth_states.c)
            ).first()
        if row is None or row.user_id != user_id or row.workspace_id != ws:
            raise LedgerError("This Google sign in did not start here. Please try again.")
        if row.expires_at < self._clock():
            raise LedgerError("This Google sign in expired. Please try again.")
        try:
            verifier = box.open(row.verifier_sealed, aad=f"state:{ws}")
            tokens = google.exchange(code=code, verifier=verifier)
            channel = google.my_channel(tokens.access_token)
        except (GoogleError, TokenBoxError) as exc:
            raise LedgerError(f"Google sign in failed: {exc}") from exc
        values = {
            "user_id": user_id,
            "channel_id": channel.channel_id,
            "channel_title": channel.title,
            "refresh_token_sealed": box.seal(tokens.refresh_token or "", aad=str(ws)),
            "access_token_sealed": box.seal(tokens.access_token, aad=str(ws)),
            "access_expires_at": self._clock() + timedelta(seconds=tokens.expires_in),
            "scopes": tokens.scope or " ".join(SCOPES),
        }
        with self.engine.begin() as conn:
            saved = conn.execute(
                pg_insert(youtube_connections)
                .values(workspace_id=ws, **values)
                .on_conflict_do_update(
                    constraint="uq_youtube_connections_workspace_id", set_=values
                )
                .returning(youtube_connections.c.created_at)
            ).one()
        return ConnectionInfo(channel.channel_id, channel.title, saved.created_at)

    def disconnect(self, ws: uuid.UUID) -> bool:
        with self.engine.begin() as conn:
            row = conn.execute(
                delete(youtube_connections)
                .where(youtube_connections.c.workspace_id == ws)
                .returning(youtube_connections.c.refresh_token_sealed)
            ).first()
        if row is None:
            return False
        if self._google is not None and self._box is not None:
            # The row is gone either way; Google also expires tokens that go unused.
            with contextlib.suppress(GoogleError, TokenBoxError):
                self._google.revoke(self._box.open(row.refresh_token_sealed, aad=str(ws)))
        return True

    def disconnect_user(self, user_id: uuid.UUID) -> int:
        """Revoke and delete every connection this user made (before their account goes)."""
        with self.engine.connect() as conn:
            spaces = (
                conn.execute(
                    select(youtube_connections.c.workspace_id).where(
                        youtube_connections.c.user_id == user_id
                    )
                )
                .scalars()
                .all()
            )
        return sum(1 for ws in spaces if self.disconnect(ws))

    def _access(self, ws: uuid.UUID) -> tuple[str, str] | None:
        """(access token, uploads playlist id) for a connected workspace, refreshed if needed."""
        row = self._connection_row(ws)
        if row is None:
            return None
        google, box = self._ready()
        try:
            access = (
                box.open(row.access_token_sealed, aad=str(ws)) if row.access_token_sealed else None
            )
            if (
                access is None
                or row.access_expires_at is None
                or (row.access_expires_at - EXPIRY_SLACK <= self._clock())
            ):
                tokens = google.refresh(box.open(row.refresh_token_sealed, aad=str(ws)))
                access = tokens.access_token
                with self.engine.begin() as conn:
                    conn.execute(
                        update(youtube_connections)
                        .where(youtube_connections.c.workspace_id == ws)
                        .values(
                            access_token_sealed=box.seal(access, aad=str(ws)),
                            access_expires_at=self._clock() + timedelta(seconds=tokens.expires_in),
                        )
                    )
            channel = google.my_channel(access)
        except (GoogleError, TokenBoxError) as exc:
            raise LedgerError(f"YouTube could not be read: {exc}") from exc
        return access, channel.uploads

    # The creator's public handle (no Google).

    def set_handle(self, ws: uuid.UUID, handle: str) -> None:
        handle = handle.strip()
        if not _HANDLE.match(handle):
            raise ValueError("Give your channel handle, such as @yourname, or its UC... id.")
        values = {"handle": handle, "channel_id": None}
        with self.engine.begin() as conn:
            conn.execute(
                pg_insert(ledger_handles)
                .values(workspace_id=ws, **values)
                .on_conflict_do_update(index_elements=["workspace_id"], set_=values)
            )

    def clear_handle(self, ws: uuid.UUID) -> bool:
        with self.engine.begin() as conn:
            return (
                conn.execute(
                    delete(ledger_handles)
                    .where(ledger_handles.c.workspace_id == ws)
                    .returning(ledger_handles.c.workspace_id)
                ).first()
                is not None
            )

    # Shorts and links.

    def _videos(
        self, ws: uuid.UUID
    ) -> tuple[Literal["youtube", "monid", "none"], list[_Video], str | None]:
        access = self._access(ws) if self._connection_row(ws) is not None else None
        if access is not None and self._google is not None:
            try:
                found = self._google.recent_shorts(access[0], access[1])
            except GoogleError as exc:
                raise LedgerError(f"YouTube could not be read: {exc}") from exc
            return (
                "youtube",
                [
                    _Video(
                        v.video_id,
                        v.title,
                        v.published_at,
                        v.duration_s,
                        v.views,
                        v.likes,
                        v.comments,
                    )
                    for v in found
                ],
                None,
            )
        handle = self.status(ws).handle
        if handle and self._monid is not None:
            try:
                _, found_public = self._monid.channel_videos(handle)
            except MonidError as exc:
                raise LedgerError(f"Public counts could not be read: {exc}") from exc
            return (
                "monid",
                [
                    _Video(
                        v.video_id, v.title, v.posted_at, v.duration_s, v.views, v.likes, v.comments
                    )
                    for v in found_public
                    if v.duration_s is None or v.duration_s <= 180
                ],
                "Public counts only: connect YouTube for retention.",
            )
        return "none", [], "Connect YouTube, or add your channel handle for public counts."

    def _predictions(self, ws: uuid.UUID) -> list[_Prediction]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                select(reports.c.id, reports.c.created_at, reports.c.payload)
                .where(reports.c.workspace_id == ws)
                .order_by(reports.c.created_at.desc())
                .limit(200)
            ).all()
        return [p for p in (_prediction(r) for r in rows) if p.value is not None]

    def shorts(self, ws: uuid.UUID) -> ShortsListing:
        source, found, note = self._videos(ws)
        linked = {e.youtube_video_id: e.id for e in self.entries(ws)}
        linked_reports = {e.report_id for e in self.entries(ws)}
        preds = [p for p in self._predictions(ws) if p.report_id not in linked_reports]
        out = []
        for v in found:
            suggestions = [
                p.report_id
                for p in preds
                if v.published_at is not None
                and p.created_at < v.published_at
                and v.duration_s is not None
                and abs(p.duration_s - v.duration_s) <= SUGGEST_LENGTH_S
            ]
            out.append(
                ShortItem(
                    v.video_id,
                    v.title,
                    v.published_at,
                    v.duration_s,
                    v.views,
                    v.likes,
                    v.comments,
                    linked.get(v.video_id),
                    suggestions,
                )
            )
        return ShortsListing(source, out, note)

    def entries(self, ws: uuid.UUID) -> list[Entry]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                select(ledger_entries)
                .where(ledger_entries.c.workspace_id == ws)
                .order_by(ledger_entries.c.published_at.desc())
            ).all()
        return [_entry(r) for r in rows]

    def _measure(
        self, ws: uuid.UUID, video: _Video, source: str, access: tuple[str, str] | None
    ) -> dict[str, Any]:
        values: dict[str, Any] = {
            "views": video.views,
            "likes": video.likes,
            "comments": video.comments,
            "counts_source": source,
            "fetched_at": self._clock(),
            "watch_ratio_5s": None,
            "relative_retention_5s": None,
            "curve": None,
        }
        duration = video.duration_s or 0.0
        if access is None or self._google is None:
            values["retention_status"] = "not_connected"
            return values
        if duration <= HOOK_SECONDS:
            values["retention_status"] = "too_short"
            return values
        start = (video.published_at or self._clock()).date()
        try:
            rows = self._google.retention(
                access[0], video.video_id, start=start, end=self._clock().date()
            )
        except GoogleError:
            values["retention_status"] = "error"
            return values
        ratio = watch_ratio_at([(x, y) for x, y, _ in rows], duration_s=duration)
        relative = watch_ratio_at(
            [(x, r) for x, _, r in rows if r is not None], duration_s=duration
        )
        values["curve"] = [[x, y] for x, y, _ in rows]
        values["watch_ratio_5s"] = ratio
        values["relative_retention_5s"] = relative
        values["retention_status"] = "ok" if ratio is not None else "not_enough_views"
        return values

    def link(self, ws: uuid.UUID, report_id: uuid.UUID, video_id: str) -> Entry:
        with self.engine.connect() as conn:
            row = conn.execute(
                select(reports.c.id, reports.c.created_at, reports.c.payload).where(
                    reports.c.id == report_id, reports.c.workspace_id == ws
                )
            ).first()
        if row is None:
            raise LookupError("No such report.")
        prediction = _prediction(row)
        if prediction.value is None:
            raise ValueError("This report has no score to compare.")
        source, found, _ = self._videos(ws)
        video = next((v for v in found if v.video_id == video_id), None)
        if video is None or video.published_at is None:
            raise LookupError("That Short is not on your channel's recent uploads.")
        access = self._access(ws) if source == "youtube" else None
        measured = self._measure(ws, video, source, access)
        try:
            with self.engine.begin() as conn:
                saved = conn.execute(
                    insert(ledger_entries)
                    .values(
                        workspace_id=ws,
                        report_id=report_id,
                        youtube_video_id=video.video_id,
                        title=video.title,
                        published_at=video.published_at,
                        duration_s=video.duration_s or 0.0,
                        predicted_rank=prediction.value,
                        predicted_low=prediction.low,
                        predicted_high=prediction.high,
                        model_version=prediction.model_version,
                        pre_registered=prediction.created_at < video.published_at,
                        **measured,
                    )
                    .returning(*ledger_entries.c)
                ).one()
        except IntegrityError as exc:
            raise ValueError("That report or Short is already linked.") from exc
        return _entry(saved)

    def unlink(self, ws: uuid.UUID, entry_id: uuid.UUID) -> bool:
        with self.engine.begin() as conn:
            return (
                conn.execute(
                    delete(ledger_entries)
                    .where(ledger_entries.c.id == entry_id, ledger_entries.c.workspace_id == ws)
                    .returning(ledger_entries.c.id)
                ).first()
                is not None
            )

    def refresh(self, ws: uuid.UUID) -> list[Entry]:
        current = self.entries(ws)[:MAX_ENTRIES]
        if not current:
            return []
        source, found, _ = self._videos(ws)
        by_id = {v.video_id: v for v in found}
        access = self._access(ws) if source == "youtube" else None
        for entry in current:
            video = by_id.get(entry.youtube_video_id) or _Video(
                entry.youtube_video_id,
                entry.title,
                entry.published_at,
                entry.duration_s,
                entry.views,
                entry.likes,
                entry.comments,
            )
            measured = self._measure(ws, video, source if source != "none" else "monid", access)
            if source == "none":
                measured.pop("counts_source")
            with self.engine.begin() as conn:
                conn.execute(
                    update(ledger_entries)
                    .where(ledger_entries.c.id == entry.id, ledger_entries.c.workspace_id == ws)
                    .values(**measured)
                )
        return self.entries(ws)

    def calibration(self, ws: uuid.UUID, *, resamples: int = 2000) -> LedgerCalibration:
        entries = self.entries(ws)
        counted = [e for e in entries if e.pre_registered and e.predicted_rank is not None]
        retention_points = [
            Point(e.predicted_rank, e.watch_ratio_5s)  # type: ignore[arg-type]
            for e in counted
            if e.retention_status == "ok" and e.watch_ratio_5s is not None
        ]
        view_points = [
            Point(e.predicted_rank, float(e.views))  # type: ignore[arg-type]
            for e in counted
            if e.views is not None
        ]
        retention = calibrate(retention_points, resamples=resamples, seed=0)
        rho = retention.rho if retention.rho is not None else 0.0
        return LedgerCalibration(
            retention=retention,
            views=calibrate(view_points, resamples=resamples, seed=0),
            half_width=half_width(retention.n, rho),
            posts_for_0_2=posts_needed(0.2, rho=rho),
            excluded_after_posting=sum(1 for e in entries if not e.pre_registered),
        )

    def outliers(self, ws: uuid.UUID) -> OwnOutliers:
        """The creator's Shorts whose watch ratio at 5 s is far from their own median. Every
        measured entry counts, made before posting or not: this is about the channel, not the
        model."""
        return own_outliers(
            [
                Post(entry_id=e.id, title=e.title, value=e.watch_ratio_5s)
                for e in self.entries(ws)
                if e.retention_status == "ok" and e.watch_ratio_5s is not None
            ]
        )


def config_from_settings(settings: Any) -> LedgerConfig:
    """The Ledger's settings from :class:`hooklab_core.config.Settings`."""

    def secret(value: Any) -> str | None:
        return value.get_secret_value() if value is not None else None

    return LedgerConfig(
        redirect_uri=f"{settings.web_public_url.rstrip('/')}/api/hl/v1/youtube/callback",
        google_client_id=settings.google_client_id,
        google_client_secret=secret(settings.google_client_secret),
        token_key=secret(settings.token_key),
        monid_api_key=secret(settings.monid_api_key),
        google_auth_url=settings.google_auth_url,
        google_token_url=settings.google_token_url,
        google_revoke_url=settings.google_revoke_url,
        youtube_data_url=settings.youtube_data_url,
        youtube_analytics_url=settings.youtube_analytics_url,
        monid_url=settings.monid_url,
    )
