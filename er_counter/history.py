"""history.txt: one line per boss kill, NG+ kills labeled (NG+1), (NG+2), ..."""
from __future__ import annotations

from pathlib import Path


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
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return line
