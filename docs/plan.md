# ER Death Counter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small always-on-top Python window that counts Elden Ring deaths (per boss, session, total), with a searchable boss list and global hotkeys.

**Architecture:** Pure logic (`state.py`, `bosses.py`) is unit-tested; `memory.py` reads the death count from `eldenring.exe` with pymem on a background thread; `ui.py` is a tkinter overlay; `app.py` wires hotkeys (`keyboard` lib) and the memory poller into the tk main loop through a `queue.Queue` (tk is touched only from the main thread).

**Tech Stack:** Python 3.11 (installed), tkinter (stdlib), `pymem`, `keyboard`, `psutil`, `pytest`.

**Spec:** `docs/design.md`

## Global Constraints

- Hotkeys: F7 search, F8 boss dead, F9 +1, F10 -1, F11 hide/show.
- Display: line 1 boss name (or `No boss selected`), line 2 `Boss: N   Session: N   Total: N`.
- History line format exactly: `{boss_name}: {deaths}` appended to `history.txt`.
- Data files (`state.json`, `history.txt`) live next to the package in `er-death-counter/`.
- If EasyAntiCheat is running, memory is never opened. Status shows `EAC detected - manual mode (F9/F10)`.
- Session counter starts at 0 on every launch; boss + total persist.
- Commits: no Co-Authored-By / attribution lines.
- No OCR, no screen reading.

## Review Focus

1. Game not running when the app starts, or closed mid-session → app keeps working manually, retries attach every 5 s, no crash.
2. Death count jumps by a lot or goes down (switched character / loaded another save) → treat as new baseline, no counters change.
3. First reading after attach → baseline only, must not add the whole lifetime total as deaths.
4. F10 when boss/session is 0 → never goes below 0.
5. Corrupt or missing `state.json` → start fresh with zeros instead of crashing.

---

### Task 1: Project setup + counter state

**Files:**
- Create: `er-death-counter/requirements.txt` (`pymem`, `keyboard`, `psutil`, `pytest`), `er-death-counter/.gitignore` (`state.json`, `history.txt`, `__pycache__/`)
- Create: `er-death-counter/er_counter/__init__.py`, `er-death-counter/er_counter/state.py`
- Test: `er-death-counter/tests/test_state.py`

**Interfaces:**
- Produces: `class CounterState` with fields `boss: str | None`, `boss_deaths: int`, `session: int`, `total: int`; methods `add_deaths(n: int) -> None` (n may be negative; adds to boss/session/total, clamped at 0), `set_boss(name: str) -> None` (resets `boss_deaths` to 0 unless same name as current), `boss_dead() -> str | None` (returns history line `f"{boss}: {boss_deaths}"`, clears boss, `boss_deaths=0`; returns None if no boss), `to_dict() -> dict`, `classmethod load(path: Path) -> CounterState`, `save(path: Path) -> None`. `load` always sets `session=0`.

- [ ] Step 1: `git init` in `er-death-counter/`, create venv `.venv`, `pip install -r requirements.txt`.
- [ ] Step 2: Write failing tests:
  - `test_add_death_counts_everywhere`: boss "Malenia", `add_deaths(1)` twice → boss_deaths 2, session 2, total 2.
  - `test_minus_never_below_zero`: fresh state, `add_deaths(-1)` → all 0.
  - `test_boss_dead_returns_line_and_clears`: boss "Malenia, Blade of Miquella", 47 deaths → returns `"Malenia, Blade of Miquella: 47"`, boss None, boss_deaths 0, session/total unchanged.
  - `test_boss_dead_without_boss_returns_none`.
  - `test_set_same_boss_keeps_count`, `test_set_new_boss_resets_count`.
  - `test_save_load_roundtrip_resets_session` (tmp_path).
  - `test_load_missing_or_corrupt_file_gives_zeros` (missing path, and file containing `{not json`).
- [ ] Step 3: Run `pytest tests/test_state.py -v` → FAIL.
- [ ] Step 4: Implement `state.py` (dataclass; `save` writes JSON atomically via temp file + `os.replace`).
- [ ] Step 5: Run tests → PASS. Commit `add counter state`.

### Task 2: Boss list + search

**Files:**
- Create: `er-death-counter/er_counter/bosses.json` (JSON list of strings), `er-death-counter/er_counter/bosses.py`
- Test: `er-death-counter/tests/test_bosses.py`

**Interfaces:**
- Produces: `load_bosses() -> list[str]` (reads bundled JSON, deduped, order kept), `search(query: str, bosses: list[str], limit: int = 15) -> list[str]`.

- [ ] Step 1: Build `bosses.json`: every boss of the base game and Shadow of the Erdtree (names as shown in game, e.g. `"Margit, the Fell Omen"`, `"Messmer the Impaler"`). Source a full list from a wiki boss page (Fextralife "Bosses" + "Shadow of the Erdtree Bosses"); expect ~160+ base and ~40 DLC entries after dedupe.
- [ ] Step 2: Write failing tests:
  - `test_search_partial_case_insensitive`: `search("male", ...)` contains `"Malenia, Blade of Miquella"`.
  - `test_search_ignores_punctuation`: `search("margit the fell")` contains `"Margit, the Fell Omen"`.
  - `test_search_prefix_matches_first`: with list `["Godrick the Grafted", "Grafted Scion"]`, `search("graft")` → `"Grafted Scion"` first (name starts with query word ranks above mid-name match).
  - `test_search_empty_query_returns_first_limit`.
  - `test_bundled_list_has_dlc_and_base`: `load_bosses()` contains `"Messmer the Impaler"` and `"Radahn"`-containing name, length > 180, no duplicates.
- [ ] Step 3: Run → FAIL. Step 4: implement (normalize = lowercase, strip non-alphanumerics to spaces; match if all query words are substrings; rank: starts-with first, then by position). Step 5: Run → PASS. Commit `add boss list and search`.

### Task 3: Memory reader + death watcher

**Files:**
- Create: `er-death-counter/er_counter/memory.py`
- Test: `er-death-counter/tests/test_memory.py`

**Interfaces:**
- Produces:
  - `eac_running() -> bool`: True if any process named `start_protected_game.exe` or `EasyAntiCheat.exe` / `EasyAntiCheat_EOS.exe` exists (psutil).
  - `class DeathReader`: `try_attach() -> bool`, `read() -> int | None` (None on any failure; drops the handle so the next `try_attach` reopens).
  - `class DeathWatcher`: `feed(value: int | None) -> int` returns deaths to add. Rules: first value after a None/start → baseline, return 0; `0 < diff <= 3` → return diff; diff <= 0 or diff > 3 → new baseline, return 0.
- Reading method (from DSDeaths / ERTools): death count is u32 at `[[base + GameDataMan] + 0x94]`, `base` = `eldenring.exe` module base. Find GameDataMan by AOB scan `48 8B 05 ?? ?? ?? ?? 48 85 C0 74 05 48 8B 40 58 C3 C3` (RIP-relative: target = match + 7 + int32 at match+3). **The AOB is unverified**; if the scan finds nothing, fall back to static RVAs by file version from ERTools (`0x3D5DF38`, else `0x3D5DF58`), accepting the first whose pointer is non-zero and gives a value in 0..100000.

- [ ] Step 1: Failing tests for `DeathWatcher` only: `test_first_value_is_baseline` (feed 389 → 0), `test_single_death` (389, 390 → 1), `test_big_jump_is_new_baseline` (389, 900 → 0, then 901 → 1), `test_decrease_is_new_baseline` (389, 10 → 0, 11 → 1), `test_none_then_value_is_baseline` (389, None, 395 → 0).
- [ ] Step 2: Run → FAIL. Step 3: implement `DeathWatcher`, `eac_running`, `DeathReader`. Step 4: Run → PASS.
- [ ] Step 5: Manual check with the user: game running (offline/Seamless), run `python -c "from er_counter.memory import DeathReader as D; d=D(); print(d.try_attach(), d.read())"` → prints `True <number>` matching the in-game/known death count; die once, rerun → +1. If wrong, adjust AOB/RVA before continuing. Commit `add memory reader`.

### Task 4: Overlay window + search popup

**Files:**
- Create: `er-death-counter/er_counter/ui.py`

**Interfaces:**
- Consumes: `CounterState`, `search`, `load_bosses`.
- Produces: `class Overlay(root: tk.Tk)` with `render(state: CounterState, status: str) -> None`, `toggle() -> None`, `open_search(bosses: list[str], on_pick: Callable[[str], None]) -> None`.

- [ ] Step 1: Overlay: borderless (`overrideredirect`), `-topmost`, top-left corner, dark semi-transparent (`-alpha 0.85`), draggable with mouse, three labels (boss, counters, small status line).
- [ ] Step 2: Search popup: Toplevel with Entry + Listbox, `focus_force()` on open; typing refilters via `search`; Up/Down moves selection; Enter picks highlighted, or the typed text if no match (custom Reforged bosses); Esc closes.
- [ ] Step 3: Manual check: `python -m er_counter.ui` demo (`if __name__ == "__main__"` with fake state) shows overlay; search "male" → Malenia appears. Commit `add overlay ui`.

### Task 5: App wiring + launcher

**Files:**
- Create: `er-death-counter/er_counter/app.py`, `er-death-counter/er_counter/__main__.py`, `er-death-counter/run.bat`, `er-death-counter/README.md` (how to run, hotkeys, "run as admin if hotkeys don't work")

**Interfaces:**
- Consumes everything above. Paths: `DATA_DIR = Path(__file__).resolve().parent.parent`.

- [ ] Step 1: `app.py`: load state; `keyboard.add_hotkey` for F7–F11 push events into a `queue.Queue`; a daemon thread loops every 0.5 s: if `eac_running()` → status EAC message, skip; else attach (retry every 5 s) and `feed(read())` → push `("deaths", n)`. Main thread `root.after(100, pump)` drains the queue, updates state, saves on every change, appends `boss_dead()` line to `history.txt`, re-renders. Status texts: `Auto: reading game`, `Waiting for Elden Ring...`, `EAC detected - manual mode (F9/F10)`.
- [ ] Step 2: `run.bat` runs `.venv\Scripts\pythonw.exe -m er_counter` from its own folder.
- [ ] Step 3: Full `pytest -v` → all pass.
- [ ] Step 4: Manual end-to-end with the user in game: F7 pick boss, die → counters +1, F8 → line in `history.txt`, restart app → boss/total kept, session 0. Commit `wire up app`.
