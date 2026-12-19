"""Wires hotkeys + game memory poller into the overlay. Run with: python -m er_counter"""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from pathlib import Path

import keyboard

from .bosses import load_bosses
from .memory import DeathReader, DeathWatcher, eac_running
from .state import CounterState
from .ui import Overlay

DATA_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = DATA_DIR / "state.json"
HISTORY_FILE = DATA_DIR / "history.txt"

HOTKEYS = {"f7": "search", "f8": "boss_dead", "f9": "plus", "f10": "minus", "f11": "toggle"}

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

POLL_SECONDS = 0.5
RETRY_SECONDS = 5.0


def poll_game(events: "queue.Queue[tuple[str, object]]", stop: threading.Event) -> None:
    """Background thread: pushes ("deaths", n) and ("status", text) events."""
    reader, watcher = DeathReader(), DeathWatcher()
    next_check = 0.0
    status = None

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
            n = watcher.feed(value)
            if n:
                events.put(("deaths", n))

    while not stop.is_set():
        err = run_safely(tick)  # never let one bad read kill auto counting
        if err:
            watcher.feed(None)
            set_status(f"Auto error: {err}")
        stop.wait(POLL_SECONDS)


def main() -> None:
    mutex = single_instance()
    if mutex is None:
        return  # already running: a second copy would double-count every death
    state = CounterState.load(STATE_FILE)
    bosses = load_bosses()
    events: "queue.Queue[tuple[str, object]]" = queue.Queue()
    stop = threading.Event()

    root = tk.Tk()
    overlay = Overlay(root)
    status = STATUS_WAITING

    def changed() -> None:
        state.save(STATE_FILE)
        overlay.render(state, status)

    def pick(name: str) -> None:
        if name not in bosses:
            state.add_custom_boss(name)  # mod boss: shows up in search next time
        state.set_boss(name)
        changed()

    def handle(kind: str, arg: object) -> None:
        nonlocal status
        if kind == "deaths":
            state.add_deaths(int(arg))
            changed()
        elif kind == "status":
            status = str(arg)
            overlay.render(state, status)
        elif kind == "plus":
            state.add_deaths(1)
            changed()
        elif kind == "minus":
            state.add_deaths(-1)
            changed()
        elif kind == "boss_dead":
            line = state.boss_dead()
            if line:
                with HISTORY_FILE.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
                changed()
        elif kind == "search":
            overlay.open_search(state.custom_bosses + bosses, pick)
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
                    overlay.render(state, status)
        except queue.Empty:
            pass
        finally:
            root.after(100, pump)

    for key, action in HOTKEYS.items():
        keyboard.add_hotkey(key, lambda a=action: events.put((a, None)))

    threading.Thread(target=poll_game, args=(events, stop), daemon=True).start()
    overlay.render(state, status)
    root.after(100, pump)
    try:
        root.mainloop()
    finally:
        stop.set()
        keyboard.unhook_all()
        state.save(STATE_FILE)
