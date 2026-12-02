"""Store the FIFO queue as UTF-8 lines in a shared file."""

import os
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

from fcntl import LOCK_EX, flock


def validate_name(name: str) -> str:
    if not isinstance(name, str) or name.splitlines() != [name]:
        raise ValueError("invalid name")
    name = name.strip()
    if not 1 <= len(name) <= 40:
        raise ValueError("invalid name")
    name.encode("utf-8")
    return name


@contextmanager
def _locked(path: Path):
    # The lock inode stays put when os.replace swaps the queue file.
    with path.with_suffix(".lock").open("a") as lock:
        flock(lock, LOCK_EX)
        yield


def _read(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def _write(path: Path, names: list[str]) -> None:
    temporary = NamedTemporaryFile(
        dir=path.parent, prefix=".queue-", mode="w", encoding="utf-8", delete=False
    )
    try:
        with temporary:
            temporary.writelines(name + "\n" for name in names)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary.name, path)
    finally:
        with suppress(FileNotFoundError):
            os.unlink(temporary.name)


def join(path: str | Path, name: str) -> int:
    name = validate_name(name)
    path = Path(path)
    with _locked(path):
        names = _read(path)
        names.append(name)
        _write(path, names)
        return len(names)


def take(path: str | Path) -> str:
    path = Path(path)
    with _locked(path):
        names = _read(path)
        if not names:
            raise LookupError("empty")
        first, *remaining = names
        _write(path, remaining)
        return first
