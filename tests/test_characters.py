from er_counter.history import history_path
from er_counter.memory import decode_name
from er_counter.state import Store


def test_first_character_gets_legacy_counts(tmp_path):
    p = tmp_path / "state.json"
    p.write_text('{"boss": "Tree Sentinel", "boss_deaths": 2, "total": 3,'
                 ' "custom_bosses": ["Mod Boss"]}', encoding="utf-8")
    store = Store.load(p)
    store.switch("gleb")
    assert (store.state.boss, store.state.boss_deaths, store.state.total) == ("Tree Sentinel", 2, 3)
    assert store.custom_bosses == ["Mod Boss"]
    store.switch("friend")
    assert (store.state.boss, store.state.total) == (None, 0)  # legacy data used only once


def test_characters_keep_separate_counts():
    store = Store()
    store.switch("solo")
    store.state.set_boss("Malenia")
    store.state.add_deaths(5)
    store.switch("coop")
    store.state.add_deaths(1)
    assert store.state.total == 1 and store.state.boss is None
    store.switch("solo")
    assert (store.state.boss, store.state.boss_deaths, store.state.total) == ("Malenia", 5, 5)


def test_known_and_needs_question():
    store = Store()
    assert store.needs_question("gleb") is False  # very first character: no question
    store.switch("gleb")
    assert store.needs_question("gleb") is False
    assert store.needs_question("friend") is True


def test_rename_moves_counts():
    store = Store()
    store.switch("gleb")
    store.state.add_deaths(4)
    store.rename("gleb", "gleb2")
    assert store.current == "gleb2"
    assert store.state.total == 4
    assert "gleb" not in store.characters


def test_guess_rename_by_same_game_death_count():
    store = Store()
    store.switch("gleb")
    store.state.game_deaths = 389
    store.switch("other")
    store.state.game_deaths = 12
    assert store.guess_rename(389) == "gleb"
    assert store.guess_rename(50) is None


def test_store_roundtrip_resets_sessions(tmp_path):
    p = tmp_path / "state.json"
    store = Store()
    store.switch("solo")
    store.state.add_deaths(3)
    store.state.game_deaths = 40
    store.switch("coop")
    store.state.add_deaths(1)
    store.add_custom_boss("Mod Boss")
    store.save(p)
    loaded = Store.load(p)
    assert loaded.current == "coop"
    assert loaded.state.total == 1 and loaded.state.session == 0
    loaded.switch("solo")
    assert loaded.state.total == 3 and loaded.state.game_deaths == 40
    assert loaded.custom_bosses == ["Mod Boss"]


def test_store_without_character_has_scratch_state():
    store = Store()
    store.state.add_deaths(1)  # manual F9 before any character is known
    assert store.state.total == 1


def test_store_load_corrupt_gives_empty(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{nope", encoding="utf-8")
    store = Store.load(p)
    assert store.current is None and store.characters == {}


def test_decode_name_stops_at_null():
    raw = "gleb".encode("utf-16-le") + b"\x00\x00" + "junk".encode("utf-16-le")
    assert decode_name(raw) == "gleb"


def test_decode_name_empty_is_none():
    assert decode_name(b"\x00" * 32) is None


def test_history_path_is_safe_filename(tmp_path):
    assert history_path(tmp_path, "gleb") == tmp_path / "history" / "gleb.txt"
    assert history_path(tmp_path, 'a/b:c*?"') == tmp_path / "history" / "a_b_c___.txt"
