import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "the-all-knowing"))
import record_fight  # noqa: E402

LOADING, MENU, PLAYING = {"loaded": False}, {"loaded": True, "character": None}, {"loaded": True, "character": "gleb"}


class FakeGame:
    """Plays the steps in order. An exception = that read fails."""
    reader = None

    def __init__(self, *steps):
        self.steps, self.checks = list(steps), 0

    def snapshot(self):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def flag(self, flag_id):
        self.checks += 1
        return True


@pytest.fixture
def run(monkeypatch):
    def go(game):
        lines = []
        clock = iter(range(0, 1000, 10))  # every round is late enough to ask if the game is open
        monkeypatch.setattr(record_fight.time, "monotonic", lambda: next(clock))
        monkeypatch.setattr(record_fight.time, "sleep", lambda s: None)
        monkeypatch.setattr(record_fight, "eac_running", lambda: False)
        monkeypatch.setattr(record_fight, "game_running", lambda: bool(game.steps))
        record_fight.record(game, lambda kind, data: lines.append((kind, data)))
        return lines
    return go


def test_game_still_starting(run):
    game = FakeGame(OSError("not there yet"), LOADING, MENU, PLAYING, PLAYING)
    kinds = [kind for kind, _ in run(game)]
    assert kinds == ["read error", "change", "change", "flag check", "change", "game closed"]
    assert game.checks == len(record_fight.KNOWN_FLAGS)  # once, and only with a character loaded


def test_failed_flag_check_is_tried_again(run, monkeypatch):
    game, tries = FakeGame(PLAYING, PLAYING), []

    def flag(flag_id):
        tries.append(flag_id)
        if len(tries) == 1:
            raise OSError("loading")
        return True
    monkeypatch.setattr(game, "flag", flag)
    kinds = [kind for kind, _ in run(game)]
    assert kinds.count("flag check") == 1 and kinds[-1] == "game closed"


def test_no_flags_before_the_game_made_them():
    class Memory:
        def read_ulonglong(self, address):
            assert address == record_fight.FLAG_MAN, "followed an empty pointer"
            return 0
    game = record_fight.Game.__new__(record_fight.Game)
    game.pm, game.base = Memory(), 0
    assert game.flag_block(10000) is None
    assert game.flag(10000800) is None
