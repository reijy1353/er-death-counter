"""Copies the counter's data to backups/<date>/ and keeps the newest few."""
from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

NAME_FORMAT = "%Y-%m-%d--%H-%M-%S"
BACKUP_NAME = re.compile(r"\d{4}-\d\d-\d\d--\d\d-\d\d-\d\d")


def _files(root: Path, names: list[str]) -> dict[str, bytes]:
    """Every file under root/<name> for the given names: relative path -> content."""
    found = {}
    for name in names:
        path = root / name
        for file in [path] if path.is_file() else sorted(path.rglob("*")):
            if file.is_file():
                found[file.relative_to(root).as_posix()] = file.read_bytes()
    return found


def list_backups(backup_dir: Path) -> list[Path]:
    """Our backups, oldest first. Anything else in the folder is left alone."""
    if not backup_dir.is_dir():
        return []
    return sorted(p for p in backup_dir.iterdir() if p.is_dir() and BACKUP_NAME.fullmatch(p.name))


def make_backup(sources: list[Path], backup_dir: Path, keep: int, now: datetime) -> Path | None:
    """Back up the sources (all in one folder). None if there was nothing new to save."""
    if keep <= 0:
        return None
    names = [s.name for s in sources]
    files = _files(sources[0].parent, names)
    backups = list_backups(backup_dir)
    if not files or (backups and _files(backups[-1], names) == files):
        return None
    target = backup_dir / now.strftime(NAME_FORMAT)
    tmp = target.with_name(target.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    for name, content in files.items():
        path = tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    tmp.rename(target)
    for old in list_backups(backup_dir)[:-keep]:
        shutil.rmtree(old)
    return target
