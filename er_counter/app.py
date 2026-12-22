"""Wires hotkeys + game memory poller into the overlay. Run with: python -m er_counter"""
from __future__ import annotations

import queue
import shutil
import threading
import time
import tkinter as tk
from pathlib import Path

import keyboard

from .bosses import load_bosses
from .history import (folder_name, import_old_kills, move_history, old_history_path,
                      write_history)
from .memory import DeathReader, DeathWatcher, NgWatcher, eac_running, game_running
from .settings import load_settings
from .state import Store, run_label
from .ui import Overlay
from .window import foreground_app, should_show

DATA_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = DATA_DIR / "state.json"
SETTINGS_FILE = DATA_DIR / "settings.ini"
HISTORY_DIR = DATA_DIR / "history"
NO_CHARACTER = "unnamed"  # history folder while no character is known

HOTKEYS = {"f6": "next_run", "f7": "search", "f8": "boss_dead", "f9": "plus", "f10": "minus",
           "f11": "toggle"}

STATUS_READING = "Auto: reading game"
STATUS_WAITING = "Waiting for Elden Ring..."
STATUS_EAC = "EAC detected - manual mode (F9/F10)"
STATUS_UNSUPPORTED = "Game version not supported - manual mode (F9/F10)"
MUTEX_NAME = "Local\\er_death_counter"


def run_safely(fn, *args) -> str | None:
    """Run fn; return None on success or a short error text instead of raising."""
    try:
        fn(*args)
        return None
    except Exception as e:  # keep the app alive no matter what one event does
        return f"{type(e).__name__}: {e}"


def single_instance(name: str = MUTEX_NAME):
    """Return a mutex handle if we're the only copy running, else None."""
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle or kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle

def reading_to_send(name: str | None, deaths: int, last: tuple | None) -> tuple | None:
    """(name, deaths) if it changed and a character is loaded. 0 deaths still counts:
    a brand new character has 0 deaths and must still be noticed."""
    if not name or (name, deaths) == last:
        return None
    return (name, deaths)


POLL_SECONDS = 0.5
RETRY_SECONDS = 5.0
VISIBILITY_MS = 250


def poll_game(events: "queue.Queue[tuple[str, object]]", stop: threading.Event) -> None:
    """Background thread: pushes ("deaths", n), ("status", text), ... events."""
    reader, watcher, ng_watcher = DeathReader(), DeathWatcher(), NgWatcher()
    next_check = 0.0
    status = None
    last_reading: list = [None]  # last (character name, game death count) sent

    def set_status(text: str) -> None:
        nonlocal status
        if text != status:
            status = text
            events.put(("status", text))

    def tick() -> None:
        nonlocal next_check
        now = time.monotonic()
        if now >= next_check:
            next_check = now + RETRY_SECONDS
            events.put(("game_running", game_running()))
            if eac_running():
                reader.detach()
                watcher.feed(None)
                set_status(STATUS_EAC)
                return
            if not reader.try_attach():
                watcher.feed(None)
                set_status(STATUS_UNSUPPORTED if reader.unsupported else STATUS_WAITING)
        if status != STATUS_EAC:
            value = reader.read()
            if value is not None:
                set_status(STATUS_READING)
                name = reader.read_name()
                send = reading_to_send(name, value, last_reading[0])
                if send:
                    last_reading[0] = send
                    events.put(("reading", send))  # before deaths: right character
                ng = ng_watcher.feed(name, value, reader.read_ng())
                if ng is not None:
                    events.put(("ng", (name, ng)))  # before deaths: right playthrough
            n = watcher.feed(value)
            if n:
                events.put(("deaths", n))

    while not stop.is_set():
        err = run_safely(tick)  # never let one bad read kill auto counting
        if err:
            watcher.feed(None)
            set_status(f"Auto error: {err}")
        stop.wait(POLL_SECONDS)


def import_old_history(store: Store) -> bool:
    """Bring characters saved before 0.3.0 over to history folders. True if there were any."""
    old = [n for n, st in store.characters.items() if st.old_format]
    if old and STATE_FILE.exists():
        backup = STATE_FILE.with_name(STATE_FILE.name + ".bak")
        if not backup.exists():
            shutil.copy2(STATE_FILE, backup)
    for name in old:
        import_old_kills(store.characters[name], old_history_path(HISTORY_DIR, name))
        write_history(HISTORY_DIR, folder_name(name, list(store.characters)), store.characters[name])
    return bool(old)


def main() -> None:
    mutex = single_instance()
    if mutex is None:
        return  # already running: a second copy would double-count every death
    settings = load_settings(SETTINGS_FILE)
    store = Store.load(STATE_FILE)
    bosses = load_bosses()
    events: "queue.Queue[tuple[str, object]]" = queue.Queue()
    stop = threading.Event()

    root = tk.Tk()
    overlay = Overlay(root, settings.opacity)
    running = False  # is eldenring.exe open?
    status = STATUS_WAITING
    pending: dict = {"name": None, "deaths": 0, "game_deaths": None,
                     "ng": None}  # unanswered new character
    save_error: str | None = None  # history files couldn't be written

    def folder(name: str | None) -> str:
        return folder_name(name, list(store.characters)) if name else NO_CHARACTER

    def render() -> None:
        parts = [pending["name"]] if pending["name"] else [store.current, run_label(store.state.run)]
        undo = "Saved! F8 again = undo" if store.state.can_undo and not pending["name"] else None
        if save_error:
            parts.append(save_error)
        elif undo and status == STATUS_READING:
            parts.append(undo)
        else:
            parts += [status, undo]
        overlay.render(store.state, " · ".join(p for p in parts if p))

    def changed() -> None:
        nonlocal save_error
        # Counts are safe in state.json even if a .txt can't be written; the next change retries.
        save_error = run_safely(write_history, HISTORY_DIR, folder(store.current), store.state)
        store.save(STATE_FILE)
        render()

    def add(n: int) -> None:
        if pending["name"]:
            pending["deaths"] += n  # applied once you answer the popup
        else:
            store.state.add_deaths(n)
        changed()

    def switch(name: str) -> None:
        had_no_character = store.current is None and name not in store.characters
        store.switch(name)
        if had_no_character and store.state.has_folder:  # counts made before the name was known
            run_safely(move_history, HISTORY_DIR, NO_CHARACTER, folder(name))
        import_old_history(store)

    def answered(name: str, renamed_from: str | None) -> None:
        if renamed_from:
            old_folder = folder(renamed_from)
            store.rename(renamed_from, name)
            run_safely(move_history, HISTORY_DIR, old_folder, folder(name))
        switch(name)
        if pending["game_deaths"]:
            store.state.game_deaths = pending["game_deaths"]
        if pending["ng"] is not None:
            store.state.game_ng_is(pending["ng"])
        n, pending["name"], pending["deaths"], pending["ng"] = pending["deaths"], None, 0, None
        if n:
            store.state.add_deaths(n)
        changed()

    def on_reading(name: str, game_deaths: int) -> None:
        if pending["name"]:
            pending["game_deaths"] = game_deaths
            return
        if name != store.current:
            if store.needs_question(name):
                pending["name"], pending["game_deaths"] = name, game_deaths
                overlay.ask_character(name, list(store.characters), store.guess_rename(game_deaths),
                                      lambda old: answered(name, old))
                render()
                return
            switch(name)
        if game_deaths:  # 0 can be a loading screen: don't overwrite the real count
            store.state.game_deaths = game_deaths
        changed()

    def on_ng(name: str, ng: int) -> None:
        if name == pending["name"]:
            pending["ng"] = ng
        elif name == store.current:
            store.state.game_ng_is(ng)
            changed()

    def pick(name: str | None) -> None:
        if name is None:  # "No boss": exploring, the boss keeps its count
            store.state.clear_boss()
            changed()
            return
        if name not in bosses:
            store.add_custom_boss(name)  # mod boss: shows up in search next time
        store.state.set_boss(name)
        changed()

    def handle(kind: str, arg: object) -> None:
        nonlocal status, running
        if kind == "deaths":
            add(int(arg))
        elif kind == "reading":
            on_reading(*arg)
        elif kind == "status":
            status = str(arg)
            render()
        elif kind == "game_running":
            running = bool(arg)
        elif kind == "plus":
            add(1)
        elif kind == "minus":
            add(-1)
        elif kind == "boss_dead":
            if store.state.boss_dead() or store.state.undo_kill():
                changed()
        elif kind == "ng":
            on_ng(*arg)
        elif kind == "next_run":
            if overlay.auto_visible:  # F6 in a browser isn't meant for us
                store.state.next_run()
                changed()
        elif kind == "search":
            overlay.open_search(store.custom_bosses + bosses, pick)
        elif kind == "toggle":
            overlay.toggle()

    def pump() -> None:
        nonlocal status
        try:
            while True:
                event = events.get_nowait()
                err = run_safely(handle, *event)
                if err:
                    status = f"Error: {err}"
                    render()
        except queue.Empty:
            pass
        finally:
            root.after(100, pump)

    def update_visibility() -> None:
        overlay.set_auto_visible(should_show(
            settings.only_over_game, running, foreground_app(), overlay.auto_visible))

    def watch_window() -> None:
        run_safely(update_visibility)
        root.after(VISIBILITY_MS, watch_window)

    for key, action in HOTKEYS.items():
        keyboard.add_hotkey(key, lambda a=action: events.put((a, None)))

    threading.Thread(target=poll_game, args=(events, stop), daemon=True).start()
    run_safely(import_old_history, store)
    changed()
    root.after(100, pump)
    watch_window()
    try:
        root.mainloop()
    finally:
        stop.set()
        keyboard.unhook_all()
        store.save(STATE_FILE)
