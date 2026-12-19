from er_counter.history import kill_line, record_kill


def test_first_kill_has_no_label():
    assert kill_line("Malenia, Blade of Miquella", 100, []) == "Malenia, Blade of Miquella: 100"


def test_second_kill_is_ng_plus_1():
    lines = ["Malenia, Blade of Miquella: 100"]
    assert kill_line("Malenia, Blade of Miquella", 110, lines) == "Malenia, Blade of Miquella (NG+1): 110"


def test_third_kill_is_ng_plus_2():
    lines = ["Radahn: 5", "Radahn (NG+1): 7", "Malenia: 3"]
    assert kill_line("Radahn", 2, lines) == "Radahn (NG+2): 2"


def test_other_boss_with_same_prefix_not_counted():
    lines = ["Tree Sentinel Duo: 4"]
    assert kill_line("Tree Sentinel", 2, lines) == "Tree Sentinel: 2"


def test_record_kill_appends_to_file(tmp_path):
    p = tmp_path / "history.txt"
    assert record_kill(p, "Margit, the Fell Omen", 9) == "Margit, the Fell Omen: 9"
    assert record_kill(p, "Margit, the Fell Omen", 4) == "Margit, the Fell Omen (NG+1): 4"
    assert p.read_text(encoding="utf-8").splitlines() == [
        "Margit, the Fell Omen: 9",
        "Margit, the Fell Omen (NG+1): 4",
    ]
