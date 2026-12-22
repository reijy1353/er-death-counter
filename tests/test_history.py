from er_counter.history import (folder_name, import_old_kills, move_history, run_text, totals_text,
                                write_history)
from er_counter.state import CounterState, Run


def example():
    s = CounterState(runs={
        0: Run(total=16, boss_counts={"Malenia": 1}, kills=[("Tree Sentinel", 2), ("Margit", 9)]),
        1: Run(total=5, kills=[("Margit", 3)]),
    })
    return s


def test_run_text():
    assert run_text(example().runs[0]) == (
        "Tree Sentinel: 2\nMargit: 9\n\nBoss deaths: 12\nOther deaths: 4\nTotal deaths: 16\n")


def test_same_boss_twice_in_one_playthrough():
    run = Run(total=6, kills=[("Tree Sentinel", 2), ("Tree Sentinel", 3), ("Tree Sentinel", 1)])
    assert run_text(run).splitlines()[:3] == [
        "Tree Sentinel: 2", "Tree Sentinel (2): 3", "Tree Sentinel (3): 1"]


def test_totals_text():
    assert totals_text(example()) == (
        "game: 16\nng1: 5\n\nBoss deaths: 15\nOther deaths: 6\nTotal deaths: 21\n")


def test_files_only_for_playthroughs_with_a_kill(tmp_path):
    s = CounterState()
    write_history(tmp_path, "gleb", s)
    assert not (tmp_path / "gleb").exists()  # nothing to say yet
    s.add_deaths(1)
    write_history(tmp_path, "gleb", s)
    assert [p.name for p in (tmp_path / "gleb").iterdir()] == ["totals.txt"]
    s.set_boss("Margit")
    s.boss_dead()
    write_history(tmp_path, "gleb", s)
    assert (tmp_path / "gleb" / "game.txt").exists()
    s.undo_kill()
    write_history(tmp_path, "gleb", s)
    assert not (tmp_path / "gleb" / "game.txt").exists()


def test_folder_from_a_lost_save_is_set_aside(tmp_path):
    for _ in range(2):  # state.json deleted twice
        s = CounterState()
        s.add_deaths(1)
        write_history(tmp_path, "gleb", s)
    (tmp_path / "gleb" / "game.txt").write_text("Margit: 9\n")
    s = CounterState()
    s.add_deaths(1)
    write_history(tmp_path, "gleb", s)
    assert (tmp_path / "gleb (old 2)" / "game.txt").read_text() == "Margit: 9\n"
    assert not (tmp_path / "gleb" / "game.txt").exists()


def test_folder_names():
    assert folder_name("gleb", ["gleb"]) == "gleb"
    assert folder_name('a/b:c*?"', []) == "a_b_c___"
    assert folder_name("gleb", ["Gleb", "gleb"]) == "gleb (2)"


def test_move_history(tmp_path):
    (tmp_path / "gleb").mkdir()
    (tmp_path / "gleb" / "game.txt").write_text("x")
    (tmp_path / "new").mkdir()
    (tmp_path / "new" / "game.txt").write_text("y")
    move_history(tmp_path, "gleb", "new")
    assert (tmp_path / "new" / "game.txt").read_text() == "x"
    assert (tmp_path / "new (old)" / "game.txt").read_text() == "y"
    move_history(tmp_path, "new", "New")  # only the case changed
    assert (tmp_path / "New" / "game.txt").read_text() == "x"


def test_import_old_kills(tmp_path):
    p = tmp_path / "gleb.txt"
    p.write_text("Tree Sentinel: 2\nnotes by me\nTree Sentinel (NG+1): 3\n", encoding="utf-8")
    s = CounterState.from_dict({"boss": None, "total": 9, "boss_counts": {"Beastman": 1}})
    assert s.old_format
    import_old_kills(s, p)
    run = s.runs[0]
    assert run.kills == [("Tree Sentinel", 2), ("Tree Sentinel", 3)]
    assert (run.boss_total, run.other, run.total, s.old_format) == (6, 3, 9, False)


def test_import_without_a_file(tmp_path):
    s = CounterState.from_dict({"total": 3})
    import_old_kills(s, tmp_path / "nope.txt")
    assert (s.total, s.runs[0].kills, s.old_format) == (3, [], False)
