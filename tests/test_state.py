from er_counter.state import CounterState, Run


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
    s = CounterState()
    s.add_deaths(53)
    s.set_boss("Malenia, Blade of Miquella")
    s.add_deaths(47)
    assert s.boss_dead() == ("Malenia, Blade of Miquella", 47)
    assert s.boss is None and s.boss_deaths == 0
    assert (s.session, s.total) == (100, 100)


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


def test_undo_brings_the_boss_back():
    s = CounterState()
    assert s.undo_kill() is False
    s.set_boss("Malenia")
    s.add_deaths(47)
    s.boss_dead()
    assert s.can_undo and s.undo_kill()
    assert (s.boss, s.boss_deaths, s.total, s.active.kills) == ("Malenia", 47, 47, [])
    assert s.boss_dead() == ("Malenia", 47)  # undone by accident: F8 saves it again


def test_no_undo_after_picking_another_boss():
    s = CounterState()
    s.set_boss("Malenia")
    s.boss_dead()
    s.set_boss("Radahn")
    s.clear_boss()
    assert not s.can_undo and s.undo_kill() is False


def test_boss_and_other_always_add_up():
    s = CounterState()
    s.add_deaths(1)
    s.set_boss("Malenia")
    s.add_deaths(2)
    s.clear_boss()
    s.add_deaths(-1)
    s.add_deaths(-1)  # only boss deaths left: nothing to take away while exploring
    assert (s.active.boss_total, s.active.other, s.total, s.session) == (2, 0, 2, 2)


def test_each_playthrough_counts_from_zero():
    s = CounterState()
    s.set_boss("Margit")
    s.add_deaths(9)
    s.game_ng_is(1)
    assert (s.run, s.boss, s.boss_deaths, s.total) == (1, None, 0, 9)
    s.set_boss("Margit")
    s.add_deaths(1)
    assert (s.boss_deaths, s.total) == (1, 10)


def test_f6_choice_stays_until_the_game_number_changes(tmp_path):
    s = CounterState()
    s.set_boss("Margit")
    s.boss_dead()
    s.game_ng_is(0)
    s.next_run()
    s.game_ng_is(0)
    assert s.run == 1
    s.save(tmp_path / "s.json")
    s = CounterState.load(tmp_path / "s.json")  # restart
    s.game_ng_is(0)
    assert s.run == 1
    s.game_ng_is(2)
    assert s.run == 2


def test_f6_goes_one_past_the_last_kill_and_wraps():
    s = CounterState()
    s.next_run()
    assert s.run == 0  # no kills yet: nowhere to go
    s.set_boss("Margit")
    s.boss_dead()
    seen = []
    for _ in range(3):
        s.next_run()
        seen.append(s.run)
    assert seen == [1, 0, 1]


def test_short_name_is_only_for_showing(tmp_path):
    from er_counter.state import Store
    store = Store()
    store.switch("gleb")
    store.state.start_fight("Knight, Warrior", "Knight & others")
    store.state.add_deaths(2)
    store.save(tmp_path / "state.json")
    state = Store.load(tmp_path / "state.json").state
    assert (state.boss, state.shown_boss, state.boss_deaths) == ("Knight, Warrior", "Knight & others", 2)
    state.start_fight("Knight, Other", "Knight & others")  # another fight with a Knight in it
    assert (state.shown_boss, state.boss_deaths) == ("Knight & others", 0)
    state.start_fight("Margit", "Margit")
    assert state.shown_boss == "Margit"
    state.clear_boss()
    assert state.shown_boss is None


LIMGRAVE, BRIDGE = (1042360800, "Limgrave"), (1044340800, "Bridge of Sacrifice")


def fight(state, name, where, deaths=0):
    state.start_fight(name, name, *where)
    state.add_deaths(deaths)


def test_same_name_in_two_places_keeps_two_counts():
    s = CounterState()
    fight(s, "Tree Sentinel", LIMGRAVE, 5)
    fight(s, "Tree Sentinel", BRIDGE, 2)
    assert (s.shown_boss, s.boss_deaths) == ("Tree Sentinel", 2)
    s.boss_dead()
    fight(s, "Tree Sentinel", LIMGRAVE, 1)
    assert s.boss_deaths == 6
    assert s.active.kills == [("Tree Sentinel#1044340800", 2)]


def test_counts_from_before_the_numbers_go_to_the_first_one_you_fight():
    s = CounterState(runs={0: Run(total=6, boss_counts={"Godrick": 6}, boss="Godrick")})
    fight(s, "Godrick", (10000800, "Stormveil Castle"), 1)
    assert s.active.boss_counts == {"Godrick#10000800": 7}
    assert s.total == 7


def test_f7_goes_on_with_the_last_boss_of_that_name():
    s = CounterState()
    fight(s, "Tree Sentinel", LIMGRAVE, 5)
    fight(s, "Tree Sentinel", BRIDGE, 2)
    s.set_boss("Margit")
    s.set_boss("Tree Sentinel")
    assert (s.boss_deaths, len(s.active.boss_counts)) == (2, 3)


def test_a_boss_picked_before_the_fight_is_the_same_boss():
    s = CounterState()
    s.set_boss("Tree Sentinel")
    s.add_deaths(3)
    fight(s, "Tree Sentinel", BRIDGE, 1)
    assert s.active.boss_counts == {"Tree Sentinel#1044340800": 4}


def test_places_are_saved_and_the_first_one_stays(tmp_path):
    from er_counter.state import Store
    store = Store()
    store.switch("gleb")
    fight(store.state, "Tree Sentinel", (1044340800, None))
    fight(store.state, "Tree Sentinel", BRIDGE)
    fight(store.state, "Tree Sentinel", (1044340800, "Weeping Peninsula"))
    store.save(tmp_path / "state.json")
    run = Store.load(tmp_path / "state.json").state.active
    assert run.places == {"Tree Sentinel#1044340800": "Bridge of Sacrifice"}


def test_undo_keeps_the_place():
    s = CounterState()
    fight(s, "Tree Sentinel", BRIDGE, 2)
    s.boss_dead()
    assert s.undo_kill() and (s.shown_boss, s.boss_deaths) == ("Tree Sentinel", 2)


def test_second_name_with_a_number():
    s = CounterState()
    fight(s, "Rennala", (14000801, "Raya Lucaria"))
    s.boss_renamed("Rennala")
    assert s.active.second_names == {}
    s.boss_renamed("Full Moon Witch")
    assert s.active.second_names == {"Rennala#14000801": "Full Moon Witch"}
