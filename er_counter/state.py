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
    game_deaths: int | None = None  # last death count the game reported for this character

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

    def clear_boss(self) -> None:
        """Not at a boss anymore (exploring). The boss keeps its count for later."""
        if self.boss is not None:
            self.boss_counts[self.boss] = self.boss_deaths
        self.boss = None
        self.boss_deaths = 0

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
            "game_deaths": self.game_deaths,
        }

    @classmethod
    def load(cls, path: Path) -> "CounterState":
        """Load saved counters; session always starts at 0. Bad/missing file -> zeros."""
        try:
            return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    @classmethod
    def from_dict(cls, data: dict) -> "CounterState":
        try:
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
            game_deaths = data.get("game_deaths")
            return cls(boss=boss, boss_deaths=boss_deaths, session=0,
                       total=max(0, int(data.get("total", 0))),
                       boss_counts=counts, custom_bosses=custom,
                       game_deaths=int(game_deaths) if game_deaths is not None else None)
        except (ValueError, TypeError, AttributeError, OverflowError):
            return cls()

    def save(self, path: Path) -> None:
        _write_json(path, self.to_dict())


def _write_json(path: Path, data: dict) -> None:
    """Write atomically (temp file + replace) so a crash never leaves a broken file."""
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


@dataclass
class Store:
    """One CounterState per in-game character, plus the shared custom boss names."""

    characters: dict[str, CounterState] = field(default_factory=dict)
    current: str | None = None
    custom_bosses: list[str] = field(default_factory=list)
    legacy: CounterState | None = None  # pre-character save: goes to the first character seen
    _scratch: CounterState = field(default_factory=CounterState)  # before any character

    @property
    def state(self) -> CounterState:
        if self.current is None:
            return self._scratch
        return self.characters[self.current]

    def needs_question(self, name: str) -> bool:
        """Ask "new or renamed?" only for an unknown name when other characters exist."""
        return name not in self.characters and bool(self.characters)

    def switch(self, name: str) -> None:
        if name not in self.characters:
            if self.legacy is not None:
                self.characters[name], self.legacy = self.legacy, None
            elif not self.characters and self._scratch != CounterState():
                self.characters[name] = self._scratch  # keep manual counts made before
                self._scratch = CounterState()
            else:
                self.characters[name] = CounterState()
        self.current = name

    def rename(self, old: str, new: str) -> None:
        self.characters[new] = self.characters.pop(old)
        if self.current in (old, new):
            self.current = new

    def guess_rename(self, game_deaths: int) -> str | None:
        for name, st in self.characters.items():
            if st.game_deaths == game_deaths:
                return name
        return None

    def add_custom_boss(self, name: str) -> None:
        if name not in self.custom_bosses:
            self.custom_bosses.append(name)

    def save(self, path: Path) -> None:
        data = {
            "current": self.current,
            "characters": {n: st.to_dict() for n, st in self.characters.items()},
            "custom_bosses": self.custom_bosses,
        }
        if self.legacy is not None:
            data["legacy"] = self.legacy.to_dict()
        _write_json(path, data)

    @classmethod
    def load(cls, path: Path) -> "Store":
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return cls()
            custom = [str(n) for n in (data.get("custom_bosses") or [])]
            if "characters" not in data:  # old single-character file
                return cls(custom_bosses=custom, legacy=CounterState.from_dict(data))
            chars = {str(n): CounterState.from_dict(d) for n, d in data["characters"].items()}
            current = data.get("current")
            legacy = CounterState.from_dict(data["legacy"]) if data.get("legacy") else None
            return cls(characters=chars, current=current if current in chars else None,
                       custom_bosses=custom, legacy=legacy)
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()
