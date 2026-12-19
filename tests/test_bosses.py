from er_counter.bosses import load_bosses, search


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
