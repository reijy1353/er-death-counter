"""history.txt: one line per boss kill, NG+ kills labeled (NG+1), (NG+2), ..."""
from __future__ import annotations

import re
from pathlib import Path


def history_path(data_dir: Path, character: str) -> Path:
    """history/<character>.txt, with characters Windows forbids in file names replaced."""
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", character).strip(" .") or "unnamed"
    return Path(data_dir) / "history" / f"{safe}.txt"


def kill_line(boss: str, deaths: int, existing_lines: list[str]) -> str:
    """Line for this kill; earlier kills of the same boss decide the NG+ label."""
    previous = sum(
        1 for line in existing_lines
        if line.startswith(f"{boss}: ") or line.startswith(f"{boss} (NG+")
    )
    label = f" (NG+{previous})" if previous else ""
    return f"{boss}{label}: {deaths}"


def record_kill(path: Path, boss: str, deaths: int) -> str:
    """Append the kill to the history file and return the line written."""
    path = Path(path)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        lines = []
    line = kill_line(boss, deaths, lines)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return line
