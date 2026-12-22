from er_counter.memory import DeathWatcher, NgWatcher, find_pattern


def test_first_value_is_baseline():
    assert DeathWatcher().feed(389) == 0


def test_single_death():
    w = DeathWatcher()
    w.feed(389)
    assert w.feed(390) == 1


def test_no_change_adds_nothing():
    w = DeathWatcher()
    w.feed(389)
    assert w.feed(389) == 0


def test_big_jump_is_new_baseline():
    w = DeathWatcher()
    w.feed(389)
    assert w.feed(900) == 0
    assert w.feed(901) == 1


def test_decrease_is_new_baseline():
    w = DeathWatcher()
    w.feed(389)
    assert w.feed(10) == 0
    assert w.feed(11) == 1


def test_none_then_value_is_baseline():
    w = DeathWatcher()
    w.feed(389)
    assert w.feed(None) == 0
    assert w.feed(395) == 0
    assert w.feed(396) == 1


def test_zero_is_loading_screen_not_a_reset():
    # Real recording: menu/rejoin shows 0 for a few seconds, then the real count.
    w = DeathWatcher()
    assert [w.feed(v) for v in (3, 0, 3, 0, 3, 4)] == [0, 0, 0, 0, 0, 1]


def test_find_pattern_with_wildcards():
    data = b"\x00\x11\x48\x8b\x05\xaa\xbb\xcc\xdd\x48\x85\xc0\x00"
    assert find_pattern(data, "48 8B 05 ?? ?? ?? ?? 48 85 C0") == 2


def test_find_pattern_missing_returns_minus_one():
    assert find_pattern(b"\x00\x01\x02", "48 8B 05") == -1


def test_ng_needs_two_equal_readings_and_is_sent_once():
    w = NgWatcher()
    assert [w.feed("gleb", 5, 1) for _ in range(4)] == [None, 1, None, None]


def test_ng_zero_on_loading_screens_is_ignored():
    w = NgWatcher()
    w.feed("gleb", 5, 1), w.feed("gleb", 5, 1)
    loading = [w.feed("gleb", 0, 0) for _ in range(5)]
    after = [w.feed("gleb", 5, 1) for _ in range(3)]
    assert loading + after == [None] * 8


def test_ng_sent_again_for_another_character():
    w = NgWatcher()
    w.feed("gleb", 5, 0), w.feed("gleb", 5, 0)
    assert [w.feed("bagdan", 9, 0) for _ in range(2)] == [None, 0]
