"""history/<character>/: game.txt, ng1.txt, ... and totals.txt, written from the saved state."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from .state import CounterState, Run, name_of
from .words import translate

OLD_KILL = re.compile(r"^(.+?)(?: \(NG\+\d+\))?: (\d+)$")  # line in a history file before 0.3.0


def file_name(run: int) -> str:
    return f"ng{run}.txt" if run else "game.txt"


def _safe(character: str) -> str:
    """Replace the characters Windows forbids in file names."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", character).strip(" .") or "unnamed"


def folder_name(character: str, characters: list[str]) -> str:
    """Folder for this character; names Windows sees as equal (Gleb / gleb) get "gleb (2)"."""
    safe, before = _safe(character), 0
    for other in characters:
        if other == character:
            break
        before += _safe(other).lower() == safe.lower()
    return f"{safe} ({before + 1})" if before else safe


def _totals(boss: int, other: int, language: str) -> list[str]:
    counts = {"Boss deaths": boss, "Other deaths": other, "Total deaths": boss + other}
    return ["", *(f"{translate(name, language)}: {n}" for name, n in counts.items())]


def run_text(run: Run, language: str = "english") -> str:
    lines, seen = [], {}
    bosses = {boss for boss, _ in run.kills} | set(run.boss_counts)
    shared = Counter(name_of(boss) for boss in bosses)
    for boss, deaths in run.kills:
        label = name_of(boss)
        if boss in run.second_names:
            label += f" ({run.second_names[boss]})"
        if shared[name_of(boss)] > 1 and boss in run.places:  # another boss has the same name
            label += f" ({run.places[boss]})"
        seen[label] = seen.get(label, 0) + 1
        again = f" ({seen[label]})" if seen[label] > 1 else ""
        lines.append(f"{label}{again}: {deaths}")
    return "\n".join(lines + _totals(run.boss_total, run.other, language)) + "\n"


def totals_text(state: CounterState, language: str = "english") -> str:
    runs = [(n, r) for n, r in sorted(state.runs.items()) if r.total or r.kills]
    lines = [f"{file_name(n)[:-4]}: {r.total}" for n, r in runs]
    return "\n".join(lines + _totals(sum(r.boss_total for _, r in runs),
                                     sum(r.other for _, r in runs), language)) + "\n"


def _free_name(folder: Path) -> Path:
    target, n = folder.with_name(f"{folder.name} (old)"), 2
    while target.exists():
        target, n = folder.with_name(f"{folder.name} (old {n})"), n + 1
    return target


def _write(path: Path, text: str) -> None:
    try:
        if path.read_text(encoding="utf-8") == text:
            return
    except (OSError, ValueError):
        pass
    path.write_text(text, encoding="utf-8")


def write_history(history_dir: Path, folder: str, state: CounterState,
                  language: str = "english") -> None:
    """Bring the character's files up to date. A folder we didn't make is set aside, not overwritten."""
    if not any(r.total or r.kills for r in state.runs.values()) and not state.has_folder:
        return
    path = Path(history_dir) / folder
    if not state.has_folder and path.exists():
        path.rename(_free_name(path))
    path.mkdir(parents=True, exist_ok=True)
    state.has_folder = True
    for n, run in state.runs.items():
        if run.kills:
            _write(path / file_name(n), run_text(run, language))
        else:
            (path / file_name(n)).unlink(missing_ok=True)  # its only kill was undone
    _write(path / "totals.txt", totals_text(state, language))


def move_history(history_dir: Path, old: str, new: str) -> None:
    """Rename a character's folder along with the character."""
    source, target = Path(history_dir) / old, Path(history_dir) / new
    if old == new or not source.exists():
        return
    if old.lower() != new.lower() and target.exists():
        target.rename(_free_name(target))
    source.rename(target)


def import_old_kills(state: CounterState, path: Path) -> None:
    """Move the kills from a pre-0.3.0 history/<name>.txt into the first playthrough."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        lines = []
    kills = [(m[1], int(m[2])) for m in map(OLD_KILL.match, lines) if m]
    run = state.runs.setdefault(0, Run())
    run.kills = kills + run.kills
    run.total = max(run.total, run.boss_total)
    state.old_format = False


def old_history_path(history_dir: Path, character: str) -> Path:
    return Path(history_dir) / f"{_safe(character)}.txt"
