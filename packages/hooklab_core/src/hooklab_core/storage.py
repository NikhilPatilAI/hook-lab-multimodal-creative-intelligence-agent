"""Object storage behind one interface: the local filesystem in dev, Azure Blob in prod (M14).

Keys are lower case relative paths such as ``videos/ab/<sha256>.mp4``. Every key is checked
before use, so no key can reach outside the storage root.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Final, Protocol

_KEY: Final = re.compile(r"^[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)*$")
_SHA: Final = re.compile(r"^[0-9a-f]{64}$")
_EXT: Final = re.compile(r"^\.[a-z0-9]{1,5}$")
MAX_KEY_LENGTH: Final = 300


class StorageError(RuntimeError):
    """A key is unsafe or missing, or the backend failed."""


def check_key(key: str) -> str:
    if len(key) > MAX_KEY_LENGTH or not _KEY.match(key) or ".." in key.split("/"):
        raise StorageError(f"unsafe storage key: {key!r}")
    return key


def video_key(sha256: str, ext: str) -> str:
    """Where an uploaded video lives, sharded by the first two hex digits of its hash."""
    ext = ext.lower()
    if not _SHA.match(sha256) or not _EXT.match(ext):
        raise ValueError(f"bad video key parts: {sha256!r}, {ext!r}")
    return f"videos/{sha256[:2]}/{sha256}{ext}"


class Storage(Protocol):
    def put_file(self, key: str, src: Path) -> None: ...

    def exists(self, key: str) -> bool: ...

    def local_path(self, key: str) -> AbstractContextManager[Path]: ...

    def delete(self, key: str) -> None: ...

    def delete_prefix(self, prefix: str) -> None:
        """Delete every object under ``prefix/`` (a run's folder, for instance)."""
        ...

    def ping(self) -> None: ...


class LocalStorage:
    """Files under one root directory. Writes go to a temp file first, then an atomic rename."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = self.root / check_key(key)
        if not path.resolve().is_relative_to(self.root.resolve()):
            raise StorageError(f"unsafe storage key: {key!r}")
        return path

    def put_file(self, key: str, src: Path) -> None:
        dest = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
        os.close(fd)
        try:
            shutil.copyfile(src, tmp)
            Path(tmp).replace(dest)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    @contextmanager
    def local_path(self, key: str) -> Iterator[Path]:
        path = self._path(key)
        if not path.is_file():
            raise StorageError(f"missing object: {key}")
        yield path

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> None:
        folder = self._path(prefix.rstrip("/"))
        if folder == self.root.resolve() or folder == self.root:
            raise StorageError("refusing to delete the storage root")
        if folder.is_dir():
            shutil.rmtree(folder)

    def ping(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if not os.access(self.root, os.W_OK):
            raise StorageError(f"storage root is not writable: {self.root}")
