from er_counter.state import CounterState


def test_add_death_counts_everywhere():
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(1)
    s.add_deaths(1)
    assert (s.boss_deaths, s.session, s.total) == (2, 2, 2)


def test_death_without_boss_counts_session_and_total():
    s = CounterState()
    s.add_deaths(1)
    assert (s.boss_deaths, s.session, s.total) == (0, 1, 1)


def test_minus_never_below_zero():
    s = CounterState()
    s.add_deaths(-1)
    assert (s.boss_deaths, s.session, s.total) == (0, 0, 0)


def test_boss_dead_returns_line_and_clears():
    s = CounterState(total=100, session=50)
    s.set_boss("Malenia, Blade of Miquella")
    s.boss_deaths = 47
    assert s.boss_dead() == ("Malenia, Blade of Miquella", 47)
    assert s.boss is None and s.boss_deaths == 0
    assert (s.session, s.total) == (50, 100)


def test_boss_dead_without_boss_returns_none():
    assert CounterState().boss_dead() is None


def test_set_same_boss_keeps_count():
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(3)
    s.set_boss("Malenia")
    assert s.boss_deaths == 3


def test_set_new_boss_resets_count():
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(3)
    s.set_boss("Radahn")
    assert s.boss == "Radahn" and s.boss_deaths == 0


def test_switch_back_resumes_boss_count():
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(47)
    s.set_boss("Radahn")
    s.add_deaths(12)
    s.set_boss("Malenia")
    assert s.boss_deaths == 47
    s.set_boss("Radahn")
    assert s.boss_deaths == 12


def test_boss_dead_resets_only_that_boss():
    s = CounterState()
    s.set_boss("Radahn")
    s.add_deaths(12)
    s.set_boss("Malenia")
    s.add_deaths(3)
    assert s.boss_dead() == ("Malenia", 3)
    s.set_boss("Malenia")
    assert s.boss_deaths == 0  # beaten -> fresh count next time (NG+)
    s.set_boss("Radahn")
    assert s.boss_deaths == 12


def test_clear_boss_keeps_count_for_later():
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(5)
    s.clear_boss()
    assert s.boss is None and s.boss_deaths == 0
    s.add_deaths(1)  # exploring death: session/total only
    assert (s.session, s.total) == (6, 6)
    s.set_boss("Malenia")
    assert s.boss_deaths == 5


def test_custom_boss_remembered_once():
    s = CounterState()
    s.add_custom_boss("Reforged Mega Boss")
    s.add_custom_boss("Reforged Mega Boss")
    assert s.custom_bosses == ["Reforged Mega Boss"]


def test_roundtrip_keeps_boss_counts_and_custom(tmp_path):
    p = tmp_path / "state.json"
    s = CounterState()
    s.set_boss("Radahn")
    s.add_deaths(12)
    s.set_boss("Malenia")
    s.add_deaths(2)
    s.add_custom_boss("Reforged Mega Boss")
    s.save(p)
    loaded = CounterState.load(p)
    assert loaded.boss == "Malenia" and loaded.boss_deaths == 2
    assert loaded.custom_bosses == ["Reforged Mega Boss"]
    loaded.set_boss("Radahn")
    assert loaded.boss_deaths == 12


def test_load_old_format_still_works(tmp_path):
    p = tmp_path / "state.json"
    p.write_text('{"boss": "Tree Sentinel", "boss_deaths": 5, "total": 7}', encoding="utf-8")
    s = CounterState.load(p)
    assert (s.boss, s.boss_deaths, s.total) == ("Tree Sentinel", 5, 7)
    s.set_boss("Margit, the Fell Omen")
    s.set_boss("Tree Sentinel")
    assert s.boss_deaths == 5


def test_save_load_roundtrip_resets_session(tmp_path):
    p = tmp_path / "state.json"
    s = CounterState()
    s.set_boss("Malenia")
    s.add_deaths(5)
    s.save(p)
    loaded = CounterState.load(p)
    assert (loaded.boss, loaded.boss_deaths, loaded.total) == ("Malenia", 5, 5)
    assert loaded.session == 0


def test_load_missing_file_gives_zeros(tmp_path):
    s = CounterState.load(tmp_path / "nope.json")
    assert (s.boss, s.boss_deaths, s.session, s.total) == (None, 0, 0, 0)


def test_load_corrupt_file_gives_zeros(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{not json", encoding="utf-8")
    s = CounterState.load(p)
    assert (s.boss, s.boss_deaths, s.session, s.total) == (None, 0, 0, 0)
