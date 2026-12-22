# 0.3.0 History Folders Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One history file per playthrough with totals, automatic NG+ switching, and F8 undo.

**Architecture:** `state.py` gets a `Run` per playthrough and stays the source of truth. `history.py` turns
runs into text files. `memory.py` reads the NG+ number and `app.py` wires it up.

**Tech Stack:** Python, tkinter, pymem (no new packages)

**Spec:** `docs/superpowers/specs/2026-12-22-history-folders-design.md`

## Global Constraints

- No recorded death or kill may get lost in the move from 0.2.0.
- `boss deaths + other deaths = total deaths`, always.

## Review Focus

- Loading screen reports NG 0 while in NG+: no switch
- `state.json` deleted: old history folder survives
- Undo of the only kill: the file goes away again
- F6 while in another app: ignored
- Restart after an F6 choice: the choice is kept

### Task 1: Playthroughs and undo (`state.py`, `tests/test_state.py`)
Produces `Run(boss, total, boss_counts, kills)` with `boss_total`, `other`; `CounterState.run`, `.active`,
`.can_undo`, `.undo_kill()`, `.game_ng_is(ng)`, `.next_run()`, `run_label(n)`
- [ ] Failing tests, implement, pass

### Task 2: Files (`history.py`, `tests/test_history.py`)
Produces `run_text(run)`, `totals_text(state)`, `folder_name(name, names)`, `write_history(dir, folder, state)`,
`move_history(dir, old, new)`, `import_old_kills(state, path)`
- [ ] Failing tests, implement, pass

### Task 3: NG+ number and app (`memory.py`, `app.py`, `tests/test_memory.py`, `tests/test_app.py`)
Produces `DeathReader.read_ng()`, `NgWatcher.feed(name, deaths, ng) -> int | None`
- [ ] Failing tests including one full run of the app with fake game events, implement, pass

### Task 4: Release
- [ ] Version, changelog, README, try the move on a copy of the real data, commit
- [ ] Tag `v0.3.0` after the user has tried it in the game
