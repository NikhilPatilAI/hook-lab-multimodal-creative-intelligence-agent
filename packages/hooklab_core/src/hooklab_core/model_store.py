"""Pinned model weights: repo, revision and checksum for every file Hook Lab downloads.

Every pin is recorded in ``docs/VERSIONS.md``. Files land in plain folders,
``<cache_dir>/models/<org>--<repo>/<revision>/``, not in the Hugging Face symlink cache: on Windows
without developer mode, huggingface_hub 2.x chains relative symlinks that Python cannot open.
Downloads are verified (SHA-256 for LFS files, the git blob SHA-1 for small files) before use, and
nothing is downloaded when ``HOOKLAB_ALLOW_MODEL_DOWNLOADS=false``.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

_REPO: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
_REVISION: Final = re.compile(r"^[0-9a-f]{40}$")
_COMPLETE: Final = ".hooklab-complete"


class ModelUnavailable(RuntimeError):
    """A model file is not cached and downloads are off, or the download failed."""


class ModelIntegrityError(ModelUnavailable):
    """A downloaded file does not match its pinned checksum."""


@dataclass(frozen=True, slots=True)
class HfFile:
    repo: str
    revision: str
    filename: str
    sha256: str | None = None
    git_sha1: str | None = None


# CTranslate2 conversions of OpenAI Whisper (MIT), checked 2026-12-09.
WHISPER_MODELS: Final = {
    "tiny": ("Systran/faster-whisper-tiny", "d90ca5fe260221311c53c58e660288d3deb8d356"),
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
}

# YuNet face detector (MIT), opencv/face_detection_yunet, checked 2026-12-09.
YUNET: Final = HfFile(
    repo="opencv/face_detection_yunet",
    revision="3cc26e7f1014a5ee5d74a42acee58bafc9d0a310",
    filename="face_detection_yunet_2023mar.onnx",
    sha256="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
)

# Multilingual text embedder (MIT), the official ONNX export in intfloat/multilingual-e5-small,
# checked 2026-12-10. 384 dimensions, matching ``EMBEDDING_DIM``.
E5_REVISION: Final = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
E5_MODEL: Final = HfFile(
    repo="intfloat/multilingual-e5-small",
    revision=E5_REVISION,
    filename="onnx/model.onnx",
    sha256="ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
)
E5_TOKENIZER: Final = HfFile(
    repo="intfloat/multilingual-e5-small",
    revision=E5_REVISION,
    filename="onnx/tokenizer.json",
    sha256="0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
)

# SigLIP 2 base/16 at 224 px (Apache-2.0), vision tower only: the ONNX export in
# onnx-community/siglip2-base-patch16-224-ONNX of google/siglip2-base-patch16-224, checked
# 2026-12-11. 768-dimension pooled image embeddings for Tier 1.
SIGLIP2_REVISION: Final = "dedd1e35000301332db9d8d769b3c0f9d5af72ad"
SIGLIP2_VISION: Final = HfFile(
    repo="onnx-community/siglip2-base-patch16-224-ONNX",
    revision=SIGLIP2_REVISION,
    filename="onnx/vision_model.onnx",
    sha256="c0573e3f4140c3a7c4e9cc5912bd6b26a033b46a6a8e8af26cbea262b163bcad",
)
SIGLIP2_VISION_INT8: Final = HfFile(
    repo="onnx-community/siglip2-base-patch16-224-ONNX",
    revision=SIGLIP2_REVISION,
    filename="onnx/vision_model_quantized.onnx",
    sha256="5f2b401c1a4fc095702a5d45348e17ad46c4f87064085365b43c6e8eaa5c0070",
)

# Piper voice for synthetic fixtures only: LibriTTS-R (CC BY 4.0), rhasspy/piper-voices.
PIPER_VOICE: Final = HfFile(
    repo="rhasspy/piper-voices",
    revision="7e394cbe8861b97c4b4bccbae60f2ce57dcd916f",
    filename="en/en_US/libritts_r/medium/en_US-libritts_r-medium.onnx",
    sha256="10bb85e071d616fcf4071f369f1799d0491492ab3c5d552ec19fb548fac13195",
)
PIPER_VOICE_CONFIG: Final = HfFile(
    repo="rhasspy/piper-voices",
    revision="7e394cbe8861b97c4b4bccbae60f2ce57dcd916f",
    filename="en/en_US/libritts_r/medium/en_US-libritts_r-medium.onnx.json",
    git_sha1="f877428b44f80af0017343815f453d7830a22864",
)


def _hf_hub_download(repo_id: str, filename: str, *, revision: str, local_dir: Path) -> str:
    from huggingface_hub import hf_hub_download

    return str(hf_hub_download(repo_id, filename, revision=revision, local_dir=local_dir))


def _snapshot_download(repo_id: str, *, revision: str, local_dir: Path) -> str:
    from huggingface_hub import snapshot_download

    return str(snapshot_download(repo_id, revision=revision, local_dir=local_dir))


def model_dir(cache_dir: Path, repo: str, revision: str) -> Path:
    """The plain folder that holds one repository at one pinned commit."""
    if not _REPO.match(repo) or ".." in repo:
        raise ValueError(f"unsafe model repository name {repo!r}")
    if not _REVISION.match(revision):
        raise ValueError(f"model revision must be a full commit hash, got {revision!r}")
    return cache_dir / "models" / repo.replace("/", "--") / revision


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _git_sha1(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def verify(path: Path, spec: HfFile) -> None:
    if spec.sha256 and _sha256(path) != spec.sha256:
        raise ModelIntegrityError(f"{spec.filename} does not match its pinned SHA-256")
    if spec.git_sha1 and _git_sha1(path) != spec.git_sha1:
        raise ModelIntegrityError(f"{spec.filename} does not match its pinned git blob hash")


def fetch_hf_file(spec: HfFile, cache_dir: Path, *, allow_download: bool = True) -> Path:
    """Return the verified local copy of one pinned file, downloading it first if allowed."""
    root = model_dir(cache_dir, spec.repo, spec.revision)
    target = (root / spec.filename).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"unsafe model file name {spec.filename!r}")
    if target.is_file():
        verify(target, spec)
        return target
    if not allow_download:
        raise ModelUnavailable(f"{spec.repo}/{spec.filename} is not cached and downloads are off")
    try:
        _hf_hub_download(spec.repo, spec.filename, revision=spec.revision, local_dir=root)
    except Exception as exc:  # network, auth, disk: all mean "not available"
        raise ModelUnavailable(
            f"{spec.repo}/{spec.filename} could not be downloaded: {exc}"
        ) from exc
    if not target.is_file():
        raise ModelUnavailable(f"{spec.repo}/{spec.filename} was not written to {root}")
    try:
        verify(target, spec)
    except ModelIntegrityError:
        target.unlink(missing_ok=True)
        raise
    return target


def fetch_hf_snapshot(
    repo: str, revision: str, cache_dir: Path, *, allow_download: bool = True
) -> Path:
    """Return a whole repository at a pinned commit, downloading it first if allowed."""
    root = model_dir(cache_dir, repo, revision)
    marker = root / _COMPLETE
    if marker.is_file():
        return root
    if not allow_download:
        raise ModelUnavailable(f"{repo}@{revision[:7]} is not cached and downloads are off")
    root.mkdir(parents=True, exist_ok=True)
    try:
        _snapshot_download(repo, revision=revision, local_dir=root)
    except Exception as exc:
        raise ModelUnavailable(f"{repo}@{revision[:7]} could not be downloaded: {exc}") from exc
    marker.write_text(revision + "\n", encoding="utf-8")
    return root
