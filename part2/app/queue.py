"""Store the FIFO queue as UTF-8 lines in a shared file."""

from pathlib import Path
from time import sleep


def validate_name(name: str) -> str:
    if not isinstance(name, str) or name.splitlines() != [name]:
        raise ValueError("invalid name")
    name = name.strip()
    if not 1 <= len(name) <= 40:
        raise ValueError("invalid name")
    name.encode("utf-8")
    return name


def _read(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def join(path: str | Path, name: str) -> int:
    name = validate_name(name)
    path = Path(path)
    names = _read(path)
    sleep(0.01)  # Widen the read/write window for the initial experiment.
    names.append(name)
    path.write_text("\n".join(names) + "\n", encoding="utf-8")
    return len(names)


def take(path: str | Path) -> str:
    path = Path(path)
    names = _read(path)
    if not names:
        raise LookupError("empty")
    first = names.pop(0)
    path.write_text("".join(name + "\n" for name in names), encoding="utf-8")
    return first
