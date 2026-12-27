"""Wires hotkeys + game memory poller into the overlay. Run with: python -m er_counter"""
from __future__ import annotations

import queue
import shutil
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path

import keyboard

from .backup import make_backup
from .bosses import fight_name, load_bosses, short_name
from .fights import FightWatcher
from .history import (folder_name, import_old_kills, move_history, old_history_path,
                      write_history)
from .memory import DeathReader, DeathWatcher, NgWatcher, eac_running, game_running
from .play import update_shortcuts
from .settings import Settings, read_settings
from .state import Store, run_label
from .themes import NO_NAME
from .ui import Overlay
from .window import foreground_app, should_show
from .words import translate

DATA_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = DATA_DIR / "state.json"
SETTINGS_FILE = DATA_DIR / "settings.ini"
HISTORY_DIR = DATA_DIR / "history"
BACKUP_DIR = DATA_DIR / "backups"
NO_CHARACTER = "unnamed"  # history folder while no character is known

HOTKEYS = {"f6": "next_run", "f7": "search", "f8": "boss_dead", "f9": "plus", "f10": "minus",
           "f11": "toggle"}

STATUS_READING = "Auto: reading game"
STATUS_NO_BOSSES = "Auto: deaths only, pick bosses with F7"
STATUS_WAITING = "Waiting for Elden Ring..."
STATUS_EAC = "EAC detected - manual mode (F9/F10)"
STATUS_UNSUPPORTED = "Game version not supported - manual mode (F9/F10)"
WAIT_FOR_CHARACTER = {"deaths", "other_deaths", "plus", "minus", "ng", "fight_start", "fight_rename",
                      "fight_won", "fight_end"}
AUTO_ERROR = "Auto error: "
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


POLL_SECONDS = 0.25
RETRY_SECONDS = 5.0
VISIBILITY_MS = 250
SETTINGS_MS = 1000
PUMP_MS = 100


def poll_game(events: "queue.Queue[tuple[str, object]]", stop: threading.Event,
              auto_boss: bool = True) -> None:
    """Background thread: pushes ("deaths", n), ("status", text), ... events."""
    reader, watcher, ng_watcher = DeathReader(), DeathWatcher(), NgWatcher()
    fights = FightWatcher()
    next_check = 0.0
    status = None
    last_reading: list = [None]  # last (character name, game death count) sent

    def set_status(text: str) -> None:
        nonlocal status
        if text != status:
            status = text
            events.put(("status", text))

    def read_fight(now: float) -> tuple[list, list, bool]:
        """(events to send before the deaths, events to send after, was this death in a fight?)"""
        before = fights.in_fight(now)
        try:
            snap = reader.read_fight(fights.group)
        except Exception:
            return [], [], before  # one bad read, e.g. while loading: keep things as they are
        found = fights.feed(snap, now)
        first, later = [], []
        for kind, *arg in found:
            if kind in ("start", "rename"):
                names = [reader.boss_reader().name(i) if i else None for i in arg]
                info = (arg[0], fight_name(names), short_name(names))
                if kind == "start":
                    info += (snap.entity, reader.boss_reader().place())
                first.append(("fight_" + kind, info))
            else:
                later.append(("fight_" + kind, None))
        return first, later, before or fights.in_fight(now)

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
                no_bosses = auto_boss and value and reader.boss_reader() is None
                set_status(STATUS_NO_BOSSES if no_bosses else STATUS_READING)
                name = reader.read_name()
                send = reading_to_send(name, value, last_reading[0])
                if send:
                    last_reading[0] = send
                    events.put(("reading", send))  # before deaths: right character
                ng = ng_watcher.feed(name, value, reader.read_ng())
                if ng is not None:
                    events.put(("ng", (name, ng)))  # before deaths: right playthrough
            first, later, in_fight = read_fight(now) if auto_boss else ([], [], True)
            n = watcher.feed(value)
            for event in first:
                events.put(event)
            if n:
                # Without boss detection every death goes to the boss on the box, like before.
                known = auto_boss and reader.boss_reader() is not None
                events.put(("other_deaths" if known and not in_fight else "deaths", n))
            for event in later:
                events.put(event)

    while not stop.is_set():
        err = run_safely(tick)  # never let one bad read kill auto counting
        if err:
            watcher.feed(None)
            set_status(AUTO_ERROR + err)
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


def changed_at(path: Path) -> int | None:
    """When the file was last written, None if it isn't there."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


def main() -> None:
    mutex = single_instance()
    if mutex is None:
        return  # already running: a second copy would double-count every death
    update_shortcuts()
    try:
        settings = read_settings(SETTINGS_FILE)
        settings_time = changed_at(SETTINGS_FILE)
    except OSError:  # locked: watch_settings tries again
        settings, settings_time = Settings(), None
    # Before loading: a broken state.json would be replaced by an empty one.
    backup_error = run_safely(make_backup, [STATE_FILE, HISTORY_DIR], BACKUP_DIR, settings.backups,
                              datetime.now())
    store = Store.load(STATE_FILE)
    bosses = load_bosses()
    events: "queue.Queue[tuple[str, object]]" = queue.Queue()
    stop = threading.Event()

    root = tk.Tk()
    overlay = Overlay(root, settings)
    running = False  # is eldenring.exe open?
    gone_since: float | None = None  # when it closed
    status = STATUS_WAITING
    # unanswered new character; its events wait until you answer
    pending: dict = {"name": None, "game_deaths": None, "events": []}
    # the fight going on now; args = short name, the boss's number, place
    fight: dict = {"on": False, "id": None, "name": None, "args": (), "boss": None}
    save_error: str | None = None  # history files couldn't be written

    def folder(name: str | None) -> str:
        return folder_name(name, list(store.characters)) if name else NO_CHARACTER

    def say(text: str | None) -> str | None:
        return translate(text, settings.language) if text else text

    def render() -> None:
        parts = [pending["name"]] if pending["name"] else [store.current, run_label(store.state.run)]
        undo = "Saved! F8 again = undo" if store.state.can_undo and not pending["name"] else None
        if save_error:
            parts.append(save_error)
        elif undo and status in (STATUS_READING, STATUS_NO_BOSSES):
            parts.append(say(undo))
        else:
            parts += [say(status), say(undo)]
        if backup_error:
            parts.append(f"Backup failed: {backup_error}")
        overlay.render(store.state, " · ".join(p for p in parts if p), say(message(undo)))

    def message(undo: str | None) -> str | None:
        """The most important thing to know right now, for themes without a status line."""
        if save_error:
            return save_error
        if status.startswith(AUTO_ERROR):
            return status
        if store.state.boss is None and store.state.nameless is not None:
            return NO_NAME
        if undo:
            return undo
        if status in (STATUS_EAC, STATUS_UNSUPPORTED):
            return status
        return f"Backup failed: {backup_error}" if backup_error else None

    def changed() -> None:
        nonlocal save_error
        # Counts are safe in state.json even if a .txt can't be written; the next change retries.
        save_error = run_safely(write_history, HISTORY_DIR, folder(store.current), store.state,
                                settings.language)
        store.save(STATE_FILE)
        render()

    def add(n: int, in_fight: bool = True) -> None:
        store.state.add_deaths(n, in_fight)
        changed()
        if n > 0:
            overlay.glow()

    def boss_name(name_id: int | None, name: str | None, *_: object) -> str | None:
        return name or store.typed_names.get(str(name_id))

    def remember(name: str) -> None:
        if name not in bosses:
            store.add_custom_boss(name)  # mod boss: shows up in search next time

    def on_fight(kind: str, arg: tuple | None) -> None:
        news = kind == "fight_start"
        if kind == "fight_start":
            fight.update(on=True, id=arg[0], name=boss_name(*arg), args=arg[2:])
            if fight["name"]:
                remember(fight["name"])
            store.state.start_fight(fight["name"], *fight["args"])
            fight["boss"] = store.state.boss
        elif kind == "fight_rename":
            if arg[1] and fight["boss"] and fight["boss"] == store.state.boss:
                store.state.boss_renamed(arg[1])
        else:
            fight["on"] = False
            if kind == "fight_won":
                news = store.state.boss_dead() is not None  # None: you were faster with F8
        changed()
        if news:
            overlay.glow()

    def on_game_running(now_running: bool) -> None:
        nonlocal running, gone_since
        if now_running:
            gone_since = None
        elif running:
            gone_since = time.monotonic()
        running = now_running
        if (gone_since is not None and time.monotonic() - gone_since >= settings.close_time
                and settings.close_with_game and not pending["name"]):
            root.after_idle(root.destroy)  # not right here: pump still needs the window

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
        waiting, pending["name"], pending["events"] = pending["events"], None, []
        for event in waiting:
            handle(*event)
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
        if name == store.current:
            store.state.game_ng_is(ng)
            changed()

    def pick(name: str | None) -> None:
        if name is None:  # "No boss": exploring, the boss keeps its count
            store.state.clear_boss()
            changed()
            return
        remember(name)
        if store.state.nameless is not None and fight["id"] is not None:
            store.typed_names[str(fight["id"])] = name  # know it next time
        store.state.set_boss(name, *(fight["args"][1:] if fight["on"] else ()))
        if fight["on"]:  # your name for him: the short name was for the old one
            fight.update(name=name, boss=store.state.boss, args=(None, *fight["args"][1:]))
            store.state.active.only_in_fight = True
        changed()

    def handle(kind: str, arg: object) -> None:
        nonlocal status
        if pending["name"] and kind in WAIT_FOR_CHARACTER:
            pending["events"].append((kind, arg))
        elif kind == "deaths":
            add(int(arg))
        elif kind == "other_deaths":
            add(int(arg), in_fight=False)
        elif kind.startswith("fight_"):
            on_fight(kind, arg)
        elif kind == "reading":
            on_reading(*arg)
        elif kind == "status":
            status = str(arg)
            render()
        elif kind == "game_running":
            on_game_running(bool(arg))
        elif kind == "plus":
            add(1)
        elif kind == "minus":
            add(-1)
        elif kind == "boss_dead":
            killed = store.state.boss_dead()
            if killed or store.state.undo_kill():
                changed()
            if killed:
                overlay.glow()
        elif kind == "ng":
            on_ng(*arg)
        elif kind == "next_run":
            if overlay.auto_visible:  # F6 in a browser isn't meant for us
                store.state.next_run()
                changed()
                overlay.say(run_label(store.state.run))
        elif kind == "search":
            if fight["on"] and fight["name"] and store.state.boss != fight["boss"]:
                store.state.start_fight(fight["name"], *fight["args"])
                changed()
            else:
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
                    overlay.say(status)  # once: the next kill or boss still gets its message
        except queue.Empty:
            pass
        finally:
            root.after(PUMP_MS, pump)

    def update_visibility() -> None:
        overlay.set_auto_visible(should_show(
            settings.only_over_game, running, foreground_app(), overlay.auto_visible))

    def watch_window() -> None:
        run_safely(update_visibility)
        root.after(VISIBILITY_MS, watch_window)

    def update_settings() -> None:
        """Saved in the settings window or by hand: show it right away."""
        nonlocal settings, settings_time
        now = changed_at(SETTINGS_FILE)
        if now is None or now == settings_time:
            return
        try:
            new = read_settings(SETTINGS_FILE)
        except OSError:
            return  # locked for a moment: keep the look, try again next time
        settings_time = now
        if new != settings:
            new_language = new.language != settings.language
            settings = new
            overlay.apply(settings)
            if new_language:
                changed()  # the status line and the history files too

    def watch_settings() -> None:
        run_safely(update_settings)
        root.after(SETTINGS_MS, watch_settings)

    for key, action in HOTKEYS.items():
        keyboard.add_hotkey(key, lambda a=action: events.put((a, None)))

    threading.Thread(target=poll_game, args=(events, stop, settings.auto_boss), daemon=True).start()
    run_safely(import_old_history, store)
    changed()
    root.after(PUMP_MS, pump)
    watch_window()
    root.after(SETTINGS_MS, watch_settings)
    try:
        root.mainloop()
    finally:
        stop.set()
        keyboard.unhook_all()
        store.save(STATE_FILE)
