"""Counter state: per-boss, session and total deaths, saved to a JSON file."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CounterState:
    boss: str | None = None
    boss_deaths: int = 0
    session: int = 0
    total: int = 0

    def add_deaths(self, n: int) -> None:
        """Add n deaths (n can be negative to undo); counters never go below 0."""
        if self.boss is not None:
            self.boss_deaths = max(0, self.boss_deaths + n)
        self.session = max(0, self.session + n)
        self.total = max(0, self.total + n)

    def set_boss(self, name: str) -> None:
        if name != self.boss:
            self.boss = name
            self.boss_deaths = 0

    def boss_dead(self) -> str | None:
        """Finish the current boss. Returns the history line, or None if no boss."""
        if self.boss is None:
            return None
        line = f"{self.boss}: {self.boss_deaths}"
        self.boss = None
        self.boss_deaths = 0
        return line

    def to_dict(self) -> dict:
        return {"boss": self.boss, "boss_deaths": self.boss_deaths, "total": self.total}

    @classmethod
    def load(cls, path: Path) -> "CounterState":
        """Load saved counters; session always starts at 0. Bad/missing file -> zeros."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            boss = data.get("boss")
            return cls(
                boss=boss if isinstance(boss, str) else None,
                boss_deaths=max(0, int(data.get("boss_deaths", 0))),
                session=0,
                total=max(0, int(data.get("total", 0))),
            )
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()

    def save(self, path: Path) -> None:
        """Write atomically (temp file + replace) so a crash never leaves a broken file."""
        path = Path(path)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        os.replace(tmp, path)
