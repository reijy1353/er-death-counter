from er_counter.fights import FightWatcher, Snapshot

OFF, ON = b"\0\0", b"\0\x80"
CAVALRY, BEAST, MALIKETH = 903150600, 902110000, 902110001
BOSS = 1043370340


def there(*bars, flags=OFF, entity=BOSS):
    return Snapshot(True, entity, bars, entity // 1000, flags)


def gone(flags=OFF):  # boss gone, fight switch still on
    return Snapshot(True, 0, (), BOSS // 1000, flags)


NO_FIGHT = Snapshot(False)


def run(steps, w=None):
    """steps: (time, snapshot). Returns every event."""
    w = w or FightWatcher()
    return [e for t, s in steps for e in w.feed(s, t)]


def test_win_like_beastman_flag_in_the_same_moment():
    assert run([(0, NO_FIGHT), (1, there(CAVALRY)), (2, there(CAVALRY)), (74, gone(ON)),
                (75, gone(ON)), (89, NO_FIGHT)]) == [("start", CAVALRY), ("won",)]


def test_win_like_nights_cavalry_bar_goes_first():
    assert run([(0, there(CAVALRY)), (125.0, there()), (126.0, gone(ON))]) == [
        ("start", CAVALRY), ("won",)]


def test_flag_a_bit_later():
    assert run([(0, there(CAVALRY)), (10, gone()), (13, gone(ON))])[-1] == ("won",)
    assert ("won",) not in run([(0, there(CAVALRY)), (10, gone()), (17, gone(ON))])


def test_leaving_or_dying_is_not_a_win():
    assert run([(0, there(CAVALRY)), (27, NO_FIGHT), (28, NO_FIGHT)]) == [("start", CAVALRY), ("end",)]


def test_flag_in_the_middle_of_the_fight_is_not_a_win():
    assert run([(0, there(CAVALRY)), (5, there(CAVALRY, flags=ON)), (20, gone(ON)), (24, gone(ON))]) == [
        ("start", CAVALRY)]


def test_boss_gone_without_a_flag_is_not_a_win():
    assert run([(0, there(CAVALRY)), (10, gone()), (90, gone())]) == [("start", CAVALRY)]


def test_name_change_is_one_fight():
    direct = [(0, there(BEAST)), (60, there(MALIKETH)), (61, there(MALIKETH)), (99, gone(ON))]
    expected = [("start", BEAST), ("rename", MALIKETH), ("won",)]
    assert run(direct) == expected
    cutscene = [(0, there(BEAST)), (60, gone()), (80, there(MALIKETH)), (99, gone(ON))]
    assert run(cutscene) == expected


def test_one_of_two_bosses_dying_is_not_a_name_change():
    assert run([(0, there(1, 2)), (30, there(2))]) == [("start", 1, 2)]


def test_beating_two_bosses_is_one_win():
    assert run([(0, there(1, 2)), (30, there(2)), (60, gone(ON)), (61, gone(ON))]) == [
        ("start", 1, 2), ("won",)]


def test_no_health_bar_then_it_shows_up():
    assert run([(0, there()), (1, there()), (2.5, there()), (3, there()), (4, there(CAVALRY))]) == [
        ("start", None), ("start", CAVALRY)]


def test_next_boss_without_a_loading_screen():
    steps = [(0, there(CAVALRY)), (10, gone(ON)), (30, there(BEAST, entity=31030800))]
    assert run(steps) == [("start", CAVALRY), ("won",), ("start", BEAST)]


def test_in_fight():
    w = FightWatcher()
    assert not w.in_fight(0)
    w.feed(there(CAVALRY), 0)
    assert w.in_fight(5)
    w.feed(NO_FIGHT, 6)
    assert w.in_fight(7) and not w.in_fight(9)
    w.feed(there(CAVALRY), 20)
    w.feed(gone(ON), 30)
    assert not w.in_fight(30.1)  # won: dying now is on you, not the boss


def test_game_closed_mid_fight():
    assert run([(0, there(CAVALRY)), (1, None), (2, None)]) == [("start", CAVALRY), ("end",)]
