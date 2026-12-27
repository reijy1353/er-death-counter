"""A fight with two bosses, from the game's health bars to the event the app gets."""
import queue

from er_counter import app
from er_counter.fights import Snapshot

NAMES = {1: "Demi-Human Chief", 2: "Demi-Human Chief", 3: "Crucible Knight"}


def start_event(monkeypatch, *bars):
    class Stop:
        done = False

        def is_set(self):
            return self.done

        def wait(self, seconds):
            self.done = True

    class Bosses:
        def name(self, i):
            return NAMES.get(i)

        def place(self):
            return "Coastal Cave"

    class Reader:
        unsupported = False
        try_attach = lambda self: True
        read = lambda self: 5
        read_name = lambda self: "gleb"
        read_ng = lambda self: 0
        boss_reader = lambda self: Bosses()
        read_fight = lambda self, group: Snapshot(True, 31150801, bars, 31150, b"\0")

    monkeypatch.setattr(app, "DeathReader", Reader)
    monkeypatch.setattr(app, "game_running", lambda: True)
    monkeypatch.setattr(app, "eac_running", lambda: False)
    events = queue.Queue()
    app.poll_game(events, Stop())
    return [arg for kind, arg in events.queue if kind == "fight_start"]


def test_names_from_the_health_bars(monkeypatch):
    assert start_event(monkeypatch, 1) == [
        (1, "Demi-Human Chief", "Demi-Human Chief", 31150801, "Coastal Cave")]
    assert start_event(monkeypatch, 1, 2) == [
        (1, "Demi-Human Chief x2", "Demi-Human Chief x2", 31150801, "Coastal Cave")]
    assert start_event(monkeypatch, 3, 1) == [
        (3, "Crucible Knight, Demi-Human Chief", "Crucible Knight & others", 31150801, "Coastal Cave")]
    assert start_event(monkeypatch, 9) == [(9, None, None, 31150801, "Coastal Cave")]
