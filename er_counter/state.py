"""Counter state: deaths per boss, playthrough and session, saved to a JSON file."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path


MAX_NG = 99


def run_label(run: int) -> str:
    """0 -> "NG", 1 -> "NG+1", ..."""
    return f"NG+{run}" if run else "NG"


def boss_id(name: str, number: int | None = None) -> str:
    """How a boss is saved: two bosses with the same name have different numbers in the game."""
    return f"{name}#{number}" if number else name


def name_of(boss: str) -> str:
    """The name without the number."""
    return re.sub(r"#\d+$", "", boss)


@dataclass
class Run:
    """One playthrough (0 = first game, 1 = NG+1, ...)."""

    boss: str | None = None
    total: int = 0
    boss_counts: dict[str, int] = field(default_factory=dict)  # bosses not beaten yet
    kills: list[tuple[str, int]] = field(default_factory=list)
    second_names: dict[str, str] = field(default_factory=dict)  # bosses that change name mid-fight
    places: dict[str, str] = field(default_factory=dict)  # where each boss is
    short_names: dict[str, str] = field(default_factory=dict)  # "A, B" -> "A & others"
    only_in_fight: bool = False  # boss picked by the game: deaths outside the fight aren't his

    @property
    def boss_total(self) -> int:
        return sum(n for _, n in self.kills) + sum(self.boss_counts.values())

    @property
    def other(self) -> int:
        return self.total - self.boss_total

    def to_dict(self) -> dict:
        return {"boss": self.boss, "total": self.total, "boss_counts": self.boss_counts,
                "kills": [list(k) for k in self.kills], "second_names": self.second_names,
                "places": self.places, "short_names": self.short_names,
                "only_in_fight": self.only_in_fight}

    @classmethod
    def from_dict(cls, data: dict) -> "Run":
        boss = data.get("boss")
        run = cls(
            boss=boss if isinstance(boss, str) else None,
            total=max(0, int(data.get("total", 0))),
            boss_counts={str(k): max(0, int(v)) for k, v in (data.get("boss_counts") or {}).items()},
            kills=[(str(b), max(0, int(n))) for b, n in (data.get("kills") or [])],
            second_names={str(k): str(v) for k, v in (data.get("second_names") or {}).items()},
            places={str(k): str(v) for k, v in (data.get("places") or {}).items()},
            short_names={str(k): str(v) for k, v in (data.get("short_names") or {}).items()},
            only_in_fight=bool(data.get("only_in_fight")),
        )
        run.total = max(run.total, run.boss_total)
        return run


@dataclass
class CounterState:
    """One character: every playthrough, plus this session."""

    runs: dict[int, Run] = field(default_factory=lambda: {0: Run()})
    run: int = 0  # playthrough being counted now
    session: int = 0
    custom_bosses: list[str] = field(default_factory=list)  # names typed in (mod bosses)
    game_deaths: int | None = None  # last death count the game reported for this character
    game_ng: int | None = None  # last NG+ number the game reported
    old_format: bool = False  # saved before 0.3.0: kills are still in history/<name>.txt
    has_folder: bool = False  # the history folder was made by us, safe to write into
    can_undo: bool = False  # last F8 can still be taken back
    nameless: int | None = None  # deaths to a boss whose name couldn't be read (None = no such boss)

    @property
    def active(self) -> Run:
        return self.runs.setdefault(self.run, Run())

    @property
    def boss(self) -> str | None:
        return self.active.boss

    @property
    def shown_boss(self) -> str | None:
        """The boss's name for the overlay. History files have the full one."""
        if self.boss is None:
            return None
        return self.active.short_names.get(self.boss) or name_of(self.boss)

    @property
    def boss_deaths(self) -> int:
        return self.active.boss_counts.get(self.boss, 0) if self.boss is not None else 0

    @property
    def total(self) -> int:
        return sum(r.total for r in self.runs.values())

    def add_deaths(self, n: int, in_fight: bool = True) -> None:
        """Add n deaths (n can be negative to undo); counters never go below 0."""
        run = self.active
        if run.boss is None:
            if self.nameless is not None and in_fight:
                self.nameless = max(0, self.nameless + n)
        elif in_fight or not run.only_in_fight:
            run.boss_counts[run.boss] = max(0, self.boss_deaths + n)
        before = run.total
        run.total = max(run.total + n, run.boss_total, 0)  # total always covers the boss deaths
        self.session = max(0, self.session + run.total - before)

    def _last_named(self, name: str) -> str:
        """Picked by name only: go on with the last unbeaten boss that has it."""
        if name in self.active.boss_counts:
            return name
        same = [b for b in (*self.active.boss_counts, self.boss) if b and name_of(b) == name]
        return self.boss if self.boss in same else same[-1] if same else name

    def _with_number(self, name: str, number: int, place: str | None) -> str:
        """This exact boss. Deaths saved with only his name (by hand, or before 0.9.0) become his."""
        run, boss = self.active, boss_id(name, number)
        if name in run.boss_counts:
            run.boss_counts[boss] = run.boss_counts.get(boss, 0) + run.boss_counts.pop(name)
            if name in run.second_names:
                run.second_names.setdefault(boss, run.second_names[name])
            if run.boss == name:
                run.boss = boss
        if place:
            run.places.setdefault(boss, place)
        return boss

    def set_boss(self, name: str, number: int | None = None, place: str | None = None) -> None:
        """Switch boss; the old boss keeps its count, the new one resumes its own."""
        name = self._with_number(name, number, place) if number else self._last_named(name)
        if name == self.boss:
            return
        run = self.active
        run.boss, run.only_in_fight = name, False
        # deaths from before you typed the name; they're in the total already
        run.boss_counts[name] = run.boss_counts.get(name, 0) + (self.nameless or 0)
        self.nameless = None
        self.can_undo = False

    def start_fight(self, name: str | None, short: str | None = None, number: int | None = None,
                    place: str | None = None) -> None:
        """The game says a boss fight started; None = the name can't be read."""
        if name is None:
            self.clear_boss()
            self.can_undo = False
            self.nameless = self.nameless or 0
        else:
            self.nameless = None  # a different boss: those deaths stay "other"
            self.set_boss(name, number, place)
            self.active.only_in_fight = True
            if short and short != name:
                self.active.short_names[self.boss] = short

    def boss_renamed(self, name: str) -> None:
        if self.boss is not None and name_of(self.boss) != name:
            self.active.second_names.setdefault(self.boss, name)

    def clear_boss(self) -> None:
        """Not at a boss anymore (exploring). The boss keeps its count for later."""
        self.active.boss = None

    def boss_dead(self) -> tuple[str, int] | None:
        """Finish the current boss. Returns (boss, deaths), or None if no boss."""
        run = self.active
        if run.boss is None:
            return None
        kill = (run.boss, run.boss_counts.pop(run.boss, 0))
        run.kills.append(kill)
        run.boss = None
        self.can_undo = True
        return kill

    def undo_kill(self) -> bool:
        """Take back the last boss_dead(); False if there's nothing to undo."""
        run = self.active
        if not self.can_undo or run.boss is not None or not run.kills:
            return False
        name, deaths = run.kills.pop()
        run.boss, run.boss_counts[name] = name, deaths
        self.can_undo = False
        return True

    def switch_run(self, run: int) -> None:
        if run != self.run:
            self.run = run
            self.can_undo = False
            self.nameless = None

    def game_ng_is(self, ng: int) -> None:
        """Follow the game, but only when its number changes: an F6 choice stays."""
        if ng != self.game_ng:
            self.game_ng = ng
            self.switch_run(ng)

    def next_run(self) -> None:
        """F6: next playthrough, up to one past the last one with a kill, then back to the first."""
        with_kills = [n for n, r in self.runs.items() if r.kills]
        with_deaths = [n for n, r in self.runs.items() if r.total]
        last = max([n + 1 for n in with_kills] + with_deaths + [self.game_ng or 0])
        self.switch_run(self.run + 1 if self.run < min(last, MAX_NG) else 0)

    def add_custom_boss(self, name: str) -> None:
        if name not in self.custom_bosses:
            self.custom_bosses.append(name)

    def to_dict(self) -> dict:
        data = {
            "run": self.run,
            "runs": {str(n): r.to_dict() for n, r in sorted(self.runs.items())},
            "custom_bosses": self.custom_bosses,
            "game_deaths": self.game_deaths,
            "game_ng": self.game_ng,
            "has_folder": self.has_folder,
        }
        if self.old_format:
            data["old_format"] = True
        return data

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
            if "runs" in data:
                runs = {int(n): Run.from_dict(r) for n, r in data["runs"].items()}
            else:  # before 0.3.0: everything was one playthrough
                old = dict(data)
                if isinstance(old.get("boss"), str):
                    old["boss_counts"] = {**(old.get("boss_counts") or {}),
                                          old["boss"]: old.get("boss_deaths", 0)}
                runs = {0: Run.from_dict(old)}
            game_deaths, game_ng = data.get("game_deaths"), data.get("game_ng")
            return cls(runs=runs or {0: Run()},
                       run=max(0, int(data.get("run", 0))),
                       custom_bosses=[str(n) for n in (data.get("custom_bosses") or [])],
                       game_deaths=int(game_deaths) if game_deaths is not None else None,
                       game_ng=int(game_ng) if game_ng is not None else None,
                       old_format="runs" not in data or bool(data.get("old_format")),
                       has_folder=bool(data.get("has_folder")))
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
    typed_names: dict[str, str] = field(default_factory=dict)  # name id -> what you typed for it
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
            "typed_names": self.typed_names,
        }
        if self._scratch != CounterState():
            data["scratch"] = self._scratch.to_dict()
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
                       custom_bosses=custom, legacy=legacy,
                       typed_names={str(k): str(v)
                                    for k, v in (data.get("typed_names") or {}).items()},
                       _scratch=CounterState.from_dict(data.get("scratch") or {"runs": {}}))
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()
