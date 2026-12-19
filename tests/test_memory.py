from er_counter.memory import DeathWatcher, find_pattern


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


def test_find_pattern_with_wildcards():
    data = b"\x00\x11\x48\x8b\x05\xaa\xbb\xcc\xdd\x48\x85\xc0\x00"
    assert find_pattern(data, "48 8B 05 ?? ?? ?? ?? 48 85 C0") == 2


def test_find_pattern_missing_returns_minus_one():
    assert find_pattern(b"\x00\x01\x02", "48 8B 05") == -1
