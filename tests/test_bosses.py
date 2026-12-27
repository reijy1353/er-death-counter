from er_counter.bosses import fight_name, load_bosses, search, short_name


def test_search_partial_case_insensitive():
    assert "Malenia, Blade of Miquella" in search("male", load_bosses())


def test_search_ignores_punctuation():
    assert "Margit, the Fell Omen" in search("margit the fell", load_bosses())


def test_search_words_in_any_order():
    assert "Malenia, Blade of Miquella" in search("miquella malenia", load_bosses())


def test_search_prefix_matches_first():
    bosses = ["Godrick the Grafted", "Grafted Scion"]
    assert search("graft", bosses)[0] == "Grafted Scion"


def test_search_empty_query_returns_first_limit():
    bosses = [f"Boss {i}" for i in range(30)]
    assert search("", bosses, limit=15) == bosses[:15]


def test_search_no_match_returns_empty():
    assert search("zzzzqq", load_bosses()) == []


def test_bundled_list_has_dlc_and_base():
    bosses = load_bosses()
    assert "Messmer the Impaler" in bosses
    assert "Starscourge Radahn" in bosses
    assert len(bosses) > 140
    assert len(bosses) == len(set(bosses))


def test_fight_name_has_everyone():
    assert fight_name(["Margit"]) == "Margit"
    assert fight_name(["Demi-Human Chief"] * 2) == "Demi-Human Chief x2"
    assert fight_name(["Crucible Knight", "Misbegotten Warrior"]) == "Crucible Knight, Misbegotten Warrior"
    assert fight_name(["A", "B", "C"]) == "A, B, C"
    assert fight_name(["A", "B", "A"]) == "A x2, B"


def test_short_name_for_the_overlay():
    assert short_name(["Margit"]) == "Margit"
    assert short_name(["Demi-Human Chief"] * 3) == "Demi-Human Chief x3"
    assert short_name(["Crucible Knight", "Misbegotten Warrior"]) == "Crucible Knight & others"
    assert short_name(["A", "A", "B"]) == "A & others"


def test_names_that_cant_be_read():
    for names in ([], [None], [None, "B"]):  # typed by hand, like any boss without a name
        assert fight_name(names) is None and short_name(names) is None
    assert fight_name(["A", None]) == short_name(["A", None]) == "A & others"
    assert fight_name(["A", "B", None]) == "A, B & others"
