"""Multilingual text embeddings on CPU: intfloat/multilingual-e5-small through ONNX Runtime.

No torch. Queries get the ``query: `` prefix and library items the ``passage: `` prefix, as the
model card asks; vectors are mean pooled over real tokens and L2 normalised, so cosine distance in
pgvector equals one minus the dot product.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol, runtime_checkable

import numpy as np

from hooklab_core.db.tables import EMBEDDING_DIM
from hooklab_core.model_store import E5_MODEL, E5_TOKENIZER, fetch_hf_file

if TYPE_CHECKING:
    from hooklab_core.config import Settings

log = logging.getLogger(__name__)

MAX_TOKENS: Final = 256
BATCH: Final = 16


class EmbedderUnavailable(RuntimeError):
    """The embedding model could not be loaded."""


@runtime_checkable
class TextEmbedder(Protocol):
    dim: int

    def embed(self, text_in: str) -> list[float]: ...

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...


class _Encoding(Protocol):
    @property
    def ids(self) -> list[int]: ...

    @property
    def attention_mask(self) -> list[int]: ...


class _Tokenizer(Protocol):
    def encode_batch(self, texts: list[str]) -> Sequence[_Encoding]: ...


class _Session(Protocol):
    def get_inputs(self) -> Sequence[Any]: ...

    def run(self, output_names: Any, input_feed: dict[str, Any]) -> Sequence[Any]: ...


class E5Embedder:
    def __init__(
        self, *, tokenizer: _Tokenizer, session: _Session, dim: int = EMBEDDING_DIM
    ) -> None:
        self.dim = dim
        self._tokenizer = tokenizer
        self._session = session
        self._inputs = {i.name for i in session.get_inputs()}

    def embed(self, text_in: str) -> list[float]:
        return self._encode([f"query: {text_in}"])[0]

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in texts])

    def _encode(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for start in range(0, len(texts), BATCH):
            encodings = self._tokenizer.encode_batch(texts[start : start + BATCH])
            ids = np.array([e.ids for e in encodings], dtype=np.int64)
            mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = np.asarray(self._session.run(None, feed)[0], dtype=np.float32)
            weights = mask[..., None].astype(np.float32)
            pooled = (hidden * weights).sum(axis=1) / np.clip(weights.sum(axis=1), 1.0, None)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            pooled = pooled / np.clip(norms, 1e-12, None)
            out.extend(row.astype(float).tolist() for row in pooled)
        return out


def _build(model_path: Path, tokenizer_path: Path) -> E5Embedder:
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=MAX_TOKENS)
    pad_id = tokenizer.token_to_id("<pad>")
    tokenizer.enable_padding(pad_id=1 if pad_id is None else pad_id, pad_token="<pad>")  # noqa: S106
    options = ort.SessionOptions()
    options.log_severity_level = 3
    session = ort.InferenceSession(
        str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
    )
    return E5Embedder(tokenizer=tokenizer, session=session)


_lock = threading.Lock()
_loaded: dict[tuple[str, bool], E5Embedder | None] = {}


def load_embedder(settings: Settings) -> E5Embedder | None:
    """The shared embedder, or ``None`` when the model cannot be loaded (downloads off and not
    cached, no network, runtime missing). Callers then fall back to full-text search only."""
    key = (str(settings.cache_dir), settings.allow_model_downloads)
    with _lock:
        if key in _loaded:
            return _loaded[key]
        embedder: E5Embedder | None
        try:
            allow = settings.allow_model_downloads
            model = fetch_hf_file(E5_MODEL, settings.cache_dir, allow_download=allow)
            tokenizer = fetch_hf_file(E5_TOKENIZER, settings.cache_dir, allow_download=allow)
            embedder = _build(model, tokenizer)
        except Exception as exc:  # missing file, runtime or a bad model: all mean "not available"
            log.warning("text embedder unavailable, retrieval uses full-text search only: %s", exc)
            embedder = None
        _loaded[key] = embedder
        return embedder


class LazyEmbedder:
    """Loads the model on first use, so services that never embed never pay for it (about
    500 MB of memory). ``get`` returns ``None`` when the model is unavailable; ``embed`` raises
    :class:`EmbedderUnavailable`."""

    dim = EMBEDDING_DIM

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get(self) -> E5Embedder | None:
        return load_embedder(self._settings)

    def _model(self) -> E5Embedder:
        model = self.get()
        if model is None:
            raise EmbedderUnavailable("the text embedding model is not available")
        return model

    def embed(self, text_in: str) -> list[float]:
        return self._model().embed(text_in)

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._model().embed_passages(texts)
