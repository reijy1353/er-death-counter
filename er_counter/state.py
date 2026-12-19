"""Counter state: per-boss, session and total deaths, saved to a JSON file."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class CounterState:
    boss: str | None = None
    boss_deaths: int = 0
    session: int = 0
    total: int = 0
    boss_counts: dict[str, int] = field(default_factory=dict)  # every boss remembers its count
    custom_bosses: list[str] = field(default_factory=list)  # names typed in (mod bosses)

    def add_deaths(self, n: int) -> None:
        """Add n deaths (n can be negative to undo); counters never go below 0."""
        if self.boss is not None:
            self.boss_deaths = max(0, self.boss_deaths + n)
            self.boss_counts[self.boss] = self.boss_deaths
        self.session = max(0, self.session + n)
        self.total = max(0, self.total + n)

    def set_boss(self, name: str) -> None:
        """Switch boss; the old boss keeps its count, the new one resumes its own."""
        if name == self.boss:
            return
        if self.boss is not None:
            self.boss_counts[self.boss] = self.boss_deaths
        self.boss = name
        self.boss_deaths = self.boss_counts.get(name, 0)

    def boss_dead(self) -> tuple[str, int] | None:
        """Finish the current boss. Returns (boss, deaths), or None if no boss."""
        if self.boss is None:
            return None
        result = (self.boss, self.boss_deaths)
        self.boss_counts.pop(self.boss, None)
        self.boss = None
        self.boss_deaths = 0
        return result

    def add_custom_boss(self, name: str) -> None:
        if name not in self.custom_bosses:
            self.custom_bosses.append(name)

    def to_dict(self) -> dict:
        counts = dict(self.boss_counts)
        if self.boss is not None:
            counts[self.boss] = self.boss_deaths
        return {
            "boss": self.boss,
            "boss_deaths": self.boss_deaths,
            "total": self.total,
            "boss_counts": counts,
            "custom_bosses": self.custom_bosses,
        }

    @classmethod
    def load(cls, path: Path) -> "CounterState":
        """Load saved counters; session always starts at 0. Bad/missing file -> zeros."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            boss = data.get("boss")
            boss = boss if isinstance(boss, str) else None
            counts = {
                str(k): max(0, int(v)) for k, v in (data.get("boss_counts") or {}).items()
            }
            custom = [str(n) for n in (data.get("custom_bosses") or [])]
            boss_deaths = max(0, int(data.get("boss_deaths", 0)))
            if boss is not None:
                counts[boss] = boss_deaths
            else:
                boss_deaths = 0
            return cls(boss=boss, boss_deaths=boss_deaths, session=0,
                       total=max(0, int(data.get("total", 0))),
                       boss_counts=counts, custom_bosses=custom)
        except (OSError, ValueError, TypeError, AttributeError, OverflowError):
            return cls()

    def save(self, path: Path) -> None:
        """Write atomically (temp file + replace) so a crash never leaves a broken file."""
        path = Path(path)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        os.replace(tmp, path)
