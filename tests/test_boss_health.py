import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "the-all-knowing"))
from boss_health import HealthLog, HealthReader, summary  # noqa: E402

SLOT, WORLD, CHR_SET, ENTRIES, BOSS = 0x1000, 0x100000, 0x200000, 0x210000, 0x300000
PLAYERS, PLAYER_ENTRIES = WORLD + 0x10EE0, 0x220000
MODULES, DATA, EFFECTS = 0x310000, 0x320000, 0x330000
HANDLE = 0x3C2C220017700007  # Tree Sentinel, from a real recording: container 0x77, index 7


class FakeGame:
    def __init__(self):
        self.memory = {}

    def put(self, address, kind, *values):
        for i, b in enumerate(struct.pack("<" + kind, *values)):
            self.memory[address + i] = b

    def read_bytes(self, address, n):
        if address < 0x1000:
            raise OSError("bad address")
        return bytes(self.memory.get(address + i, 0) for i in range(n))

    def read_ulonglong(self, address):
        return struct.unpack("<Q", self.read_bytes(address, 8))[0]


def effect(game, i, effect_id, rate, last=False):
    entry, param = 0x340000 + i * 0x100, 0x350000 + i * 0x100
    game.put(entry, "Qi", param, effect_id)
    game.put(entry + 0x30, "Q", 0 if last else entry + 0x100)
    game.put(param + 0x10, "f", rate)


@pytest.fixture
def game():
    g = FakeGame()
    g.put(SLOT, "Q", WORLD)
    g.put(WORLD + 0x1DED8 + 0x77 * 8, "Q", CHR_SET)
    g.put(CHR_SET + 0x10, "I4xQ", 16, ENTRIES)
    g.put(ENTRIES + 7 * 0x10, "Q", BOSS)
    g.put(BOSS + 8, "Q", HANDLE)
    g.put(BOSS + 0x178, "Q", EFFECTS)
    g.put(BOSS + 0x190, "Q", MODULES)
    g.put(MODULES, "Q", DATA)
    g.put(DATA + 0x138, "4i", 4000, 4800, 4800, 1000)
    g.put(EFFECTS + 8, "Q", 0x340000)
    effect(g, 0, 7000, 3.0)
    effect(g, 1, 90, 1.0)
    effect(g, 2, 7400, 1.6, last=True)
    g.put(PLAYERS + 0x10, "I4xQ", 6, PLAYER_ENTRIES)
    g.put(PLAYER_ENTRIES, "Q", 0x400000)
    g.put(PLAYER_ENTRIES + 0x20, "Q", 0x410000)
    return g


EXPECTED = {"hp": 4000, "max_hp": 4800, "base_hp": 1000, "players": 2,
            "effects": [{"id": 7000, "hp_rate": 3.0}, {"id": 7400, "hp_rate": 1.6}]}


def test_reads_the_boss(game):
    assert HealthReader(game, SLOT).read(HANDLE) == EXPECTED


def test_boss_in_another_place_of_its_list(game):
    game.put(ENTRIES + 7 * 0x10, "Q", 0)
    game.put(ENTRIES + 3 * 0x10, "Q", BOSS)
    assert HealthReader(game, SLOT).read(HANDLE) == EXPECTED


def test_list_moved_by_a_game_update(game):
    game.put(WORLD + 0x1DED8 + 0x77 * 8, "Q", 0)
    game.put(WORLD + 0x1DF08 + 0x77 * 8, "Q", CHR_SET)
    assert HealthReader(game, SLOT).read(HANDLE) == EXPECTED


def test_never_another_enemy(game):
    game.put(BOSS + 8, "Q", HANDLE + 1)
    assert HealthReader(game, SLOT).read(HANDLE) is None


def test_loading_screen(game):
    game.put(SLOT, "Q", 0)
    assert HealthReader(game, SLOT).read(HANDLE) is None


def test_effects_in_a_circle_end(game):
    game.put(0x340200 + 0x30, "Q", 0x340000)
    assert len(HealthReader(game, SLOT).read(HANDLE)["effects"]) == 2


def test_summary():
    assert summary("Tree Sentinel", EXPECTED) == (
        "Tree Sentinel | players: 2 | health: 4800 = 1000 x 4.80 | effects: 7000 x3.00, 7400 x1.60")


def test_log_writes_once_it_is_stable():
    log, start, joined = HealthLog(), {**EXPECTED, "max_hp": 1000}, {**EXPECTED, "players": 3}
    out = [log.feed("A", r, t) for r, t in (
        (start, 0.0), (EXPECTED, 0.1), (EXPECTED, 0.9), ({**EXPECTED, "hp": 5}, 1.2), (EXPECTED, 5.0),
        (joined, 6.0), (joined, 7.1))]
    assert out == [False, False, False, True, False, False, True]
    log.clear()  # the next try
    assert [log.feed("A", joined, t) for t in (20.0, 21.1)] == [False, True]


def test_recorder_writes_the_health_file(tmp_path, monkeypatch):
    import record_fight

    class Reader:
        def read(self, handle):
            assert handle == HANDLE
            return EXPECTED
    lines = []
    watch = record_fight.HealthWatch(lambda: Reader(), tmp_path / "health.txt", lambda *a: lines.append(a))
    bars = [{"name": "Tree Sentinel", "id": 1, "handle": hex(HANDLE)}]
    for t in (0.0, 0.1, 0.6, 1.2, 1.8):
        watch.tick(bars, t)
    assert [kind for kind, _ in lines] == ["health"]
    text = (tmp_path / "health.txt").read_text(encoding="utf-8")
    assert summary("Tree Sentinel", EXPECTED) in text and text.count("\n") == 1


def test_recorder_goes_on_if_health_fails(tmp_path):
    import record_fight
    lines, tries = [], []

    def broken():
        tries.append(1)
        raise OSError("bad address")
    watch = record_fight.HealthWatch(broken, tmp_path / "health.txt", lambda *a: lines.append(a))
    bars = [{"name": "A", "id": 1, "handle": hex(HANDLE)}]
    for t in range(4):
        watch.tick(bars, t / 1.0)
    assert len(lines) == 1 and "bad address" in lines[0][1]  # said once
    assert len(tries) == 1  # and it waits a bit before trying again


def health(base, most, *rates):
    return {"hp": most, "max_hp": most, "base_hp": base, "players": 1,
            "effects": [{"id": i, "hp_rate": r} for i, r in rates]}


@pytest.mark.parametrize("numbers, text", [  # all read from the real game
    (health(3000, 6299, (7030, 1.4), (5600, .5), (19396, 3.0), (7430, 3.6786)),
     "effects: 7030 x1.40, 5600 x0.50, 19396 x3.00 | not counted: 7430 x3.68"),
    (health(4786, 6126, (7040, 1.6), (7440, 3.25), (160212, .8)),
     "effects: 7040 x1.60, 160212 x0.80 | not counted: 7440 x3.25"),
    (health(1000, 7777, (1, 2.0)), "effects (don't add up): 1 x2.00"),
])
def test_effects_the_game_does_not_count(numbers, text):
    assert summary("A", numbers).endswith(text)
