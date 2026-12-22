"""Runs the whole app with a fake game and fake hotkeys, in a temp folder."""
import json

import pytest

from er_counter import app
from er_counter.ui import NO_NAME, Overlay


@pytest.fixture
def play(tmp_path, monkeypatch):
    """play(steps): each step is an event tuple, or a function called with the overlay."""
    monkeypatch.setattr(app, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(app, "SETTINGS_FILE", tmp_path / "settings.ini")
    monkeypatch.setattr(app, "HISTORY_DIR", tmp_path / "history")
    monkeypatch.setattr(app, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.setattr(app, "PUMP_MS", 5)
    monkeypatch.setattr(app, "VISIBILITY_MS", 5)
    monkeypatch.setattr(app, "single_instance", lambda: 1)
    monkeypatch.setattr(app, "foreground_app", lambda: "game")
    monkeypatch.setattr(app.keyboard, "add_hotkey", lambda *a: None)
    monkeypatch.setattr(app.keyboard, "unhook_all", lambda: None)

    def run(steps):
        box = {}

        class TestOverlay(Overlay):
            def __init__(self, *a):
                super().__init__(*a)
                box["overlay"] = self
                self.root.after(20, lambda: step(list(steps)))

            def ask_character(self, name, existing, guess, on_answer):
                box["answer"] = on_answer

            def open_search(self, bosses, on_pick):
                box["pick"] = on_pick

        def step(left):
            ov = box["overlay"]
            if not left:
                ov.root.destroy()
                return
            first, rest = left[0], left[1:]
            if callable(first):
                first(box)
            else:
                box["events"].put(first)
            ov.root.after(40, lambda: step(rest))  # several rounds of the app's own timers

        monkeypatch.setattr(app, "Overlay", TestOverlay)
        monkeypatch.setattr(app, "poll_game", lambda events, stop, auto: box.update(events=events))
        errors = []
        monkeypatch.setattr("tkinter.Tk.report_callback_exception",
                            lambda self, *exc: errors.append(exc))
        app.main()
        assert not errors
        return box

    return run


def text(path):
    return path.read_text(encoding="utf-8")


def status_is(part):
    def check(box):
        assert part in box["overlay"].status_label.cget("text")
    return check


READING = ("status", app.STATUS_READING)


def test_kill_undo_and_ng_plus(play, tmp_path):
    play([
        READING, ("reading", ("gleb", 5)), ("ng", ("gleb", 0)), status_is("gleb · NG · Auto"),
        ("search", None), lambda b: b["pick"]("Margit"), ("deaths", 2),
        ("boss_dead", None), status_is("gleb · NG · Saved! F8 again = undo"),
        ("boss_dead", None), status_is("gleb · NG · Auto"),
        ("boss_dead", None), ("plus", None),
        ("ng", ("gleb", 1)), status_is("gleb · NG+1"), ("deaths", 1),
    ])
    folder = tmp_path / "history" / "gleb"
    assert text(folder / "game.txt") == (
        "Margit: 2\n\nBoss deaths: 2\nOther deaths: 1\nTotal deaths: 3\n")
    assert text(folder / "totals.txt").startswith("game: 3\nng1: 1\n")
    assert not (folder / "ng1.txt").exists()  # no kill there yet


def test_move_from_020(play, tmp_path):
    old = {"current": "gleb", "custom_bosses": [], "characters": {
        "gleb": {"boss": None, "boss_deaths": 0, "total": 6, "boss_counts": {"Beastman": 1},
                 "custom_bosses": [], "game_deaths": 6},
        "bagdan": {"boss": None, "boss_deaths": 0, "total": 15, "boss_counts": {},
                   "custom_bosses": [], "game_deaths": 15}}}
    (tmp_path / "state.json").write_text(json.dumps(old))
    (tmp_path / "history").mkdir()
    (tmp_path / "history" / "gleb.txt").write_text("Tree Sentinel: 2\n")
    (tmp_path / "history" / "bagdan.txt").write_text("Tree Sentinel: 15\n")
    play([READING])
    play([READING])  # the second launch must not import again
    h = tmp_path / "history"
    assert text(h / "gleb" / "game.txt") == (
        "Tree Sentinel: 2\n\nBoss deaths: 3\nOther deaths: 3\nTotal deaths: 6\n")
    assert text(h / "bagdan" / "game.txt") == (
        "Tree Sentinel: 15\n\nBoss deaths: 15\nOther deaths: 0\nTotal deaths: 15\n")
    assert text(h / "gleb.txt") == "Tree Sentinel: 2\n"
    assert json.loads(text(tmp_path / "state.json.bak")) == old


def test_rename_takes_the_folder_along(play, tmp_path):
    play([
        ("reading", ("gleb", 5)), ("deaths", 1),
        ("reading", ("gleb2", 6)), ("ng", ("gleb2", 1)), ("deaths", 1),
        lambda b: b["answer"]("gleb"),
    ])
    assert [p.name for p in (tmp_path / "history").iterdir()] == ["gleb2"]
    assert text(tmp_path / "history" / "gleb2" / "totals.txt").startswith("game: 1\nng1: 1\n")


def test_counts_before_the_name_is_known_move_to_the_character(play, tmp_path):
    play([("plus", None), ("reading", ("gleb", 5))])
    assert [p.name for p in (tmp_path / "history").iterdir()] == ["gleb"]


def test_f6_only_works_while_the_box_can_show(play, tmp_path, monkeypatch):
    kill = [("reading", ("gleb", 5)), ("search", None), lambda b: b["pick"]("Margit"),
            ("boss_dead", None)]
    play(kill + [("next_run", None), status_is("NG+1"), ("next_run", None),
                 lambda b: b["overlay"].set_auto_visible(False),
                 lambda b: monkeypatch.setattr(app, "foreground_app", lambda: None)])
    monkeypatch.setattr(app, "foreground_app", lambda: "other")
    play([("game_running", True), status_is("NG"), status_is("NG"), status_is("NG"),
          ("next_run", None)])
    assert json.loads(text(tmp_path / "state.json"))["characters"]["gleb"]["run"] == 0


def test_locked_history_file_does_not_lose_counts(play, tmp_path, monkeypatch):
    def locked(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(app, "write_history", locked)
    play([("reading", ("gleb", 5)), ("deaths", 2), status_is("PermissionError")])
    state = json.loads(text(tmp_path / "state.json"))
    assert state["characters"]["gleb"]["runs"]["0"]["total"] == 2


GLEB = [READING, ("reading", ("gleb", 5))]


def boss_is(name):
    def check(box):
        assert box["overlay"].boss_label.cget("text") == name
    return check


def game_txt(tmp_path):
    return text(tmp_path / "history" / "gleb" / "game.txt")


def test_whole_fight_without_pressing_anything(play, tmp_path):
    play(GLEB + [
        ("fight_start", (1, "Beast Clergyman")), boss_is("Beast Clergyman"), ("deaths", 1),
        ("fight_end", None), boss_is("Beast Clergyman"), ("other_deaths", 1),
        ("fight_start", (1, "Beast Clergyman")), ("fight_rename", (2, "Maliketh")),
        boss_is("Beast Clergyman"), ("deaths", 1), ("fight_end", None),
        ("fight_start", (1, "Beast Clergyman")), ("fight_won", None),
        status_is("Saved! F8 again = undo"), boss_is("No boss selected"),
    ])
    assert game_txt(tmp_path) == (
        "Beast Clergyman (Maliketh): 2\n\nBoss deaths: 2\nOther deaths: 1\nTotal deaths: 3\n")


def test_f8_before_the_counter_notices_saves_once(play, tmp_path):
    play(GLEB + [("fight_start", (1, "Margit")), ("boss_dead", None), ("fight_won", None),
                 status_is("Saved!")])
    assert game_txt(tmp_path).count("Margit") == 1


def test_undo_an_automatic_kill(play, tmp_path):
    play(GLEB + [("fight_start", (1, "Margit")), ("deaths", 3), ("fight_won", None),
                 ("boss_dead", None), boss_is("Margit")])
    assert not (tmp_path / "history" / "gleb" / "game.txt").exists()


def test_boss_picked_by_hand_counts_every_death(play, tmp_path):
    play(GLEB + [("search", None), lambda b: b["pick"]("Margit"), ("other_deaths", 2),
                 ("boss_dead", None)])
    assert game_txt(tmp_path).startswith("Margit: 2\n")


def test_f7_in_a_fight_takes_the_boss_from_the_health_bar(play):
    play(GLEB + [("fight_start", (1, "Margit")), ("search", None),
                 lambda b: b.pop("pick")("Godrick"), boss_is("Godrick"),
                 ("fight_end", None), ("fight_start", (1, "Margit")),
                 ("boss_dead", None), boss_is("No boss selected"),
                 ("search", None), boss_is("Margit"), box_has_no_search])


def box_has_no_search(box):
    assert "pick" not in box


def test_name_that_cannot_be_read(play, tmp_path):
    play(GLEB + [
        ("fight_start", (77, None)), boss_is(NO_NAME), ("deaths", 2), ("fight_end", None),
        ("other_deaths", 1), ("search", None), lambda b: b["pick"]("Weird Boss"),
        ("fight_start", (77, None)), boss_is("Weird Boss"),  # remembered
        ("deaths", 1), ("fight_won", None),
    ])
    assert game_txt(tmp_path) == (
        "Weird Boss: 3\n\nBoss deaths: 3\nOther deaths: 1\nTotal deaths: 4\n")


def test_fight_during_the_new_character_question(play, tmp_path):
    play(GLEB + [("reading", ("bagdan", 9)), ("fight_start", (1, "Margit")), ("deaths", 1),
                 ("fight_won", None), lambda b: b["answer"](None)])
    assert text(tmp_path / "history" / "bagdan" / "game.txt").startswith("Margit: 1\n")
    assert not (tmp_path / "history" / "gleb").exists()


def test_boss_on_the_box_after_a_restart_still_only_counts_in_fights(play, tmp_path):
    play(GLEB + [("fight_start", (1, "Margit")), ("deaths", 1), ("fight_end", None)])
    play([READING, boss_is("Margit"), ("other_deaths", 1), ("boss_dead", None)])
    assert game_txt(tmp_path).startswith("Margit: 1\n")


def test_broken_state_is_backed_up_before_it_is_replaced(play, tmp_path):
    (tmp_path / "state.json").write_text("{broken")
    play([READING])
    [backup] = (tmp_path / "backups").iterdir()
    assert text(backup / "state.json") == "{broken"


def test_failed_backup_is_shown_and_counting_goes_on(play, tmp_path):
    (tmp_path / "state.json").write_text("{}")
    (tmp_path / "backups").write_text("a file where the folder should be")
    play(GLEB + [("deaths", 1), status_is("Backup failed")])
    assert '"total": 1' in text(tmp_path / "state.json")


def test_friend_wins_while_you_are_down(play, tmp_path):
    play(GLEB + [("fight_start", (1, "Beastman")), ("deaths", 5), ("fight_won", None),
                 ("late_deaths", 1), ("other_deaths", 1)])
    assert game_txt(tmp_path) == (
        "Beastman: 6\n\nBoss deaths: 6\nOther deaths: 1\nTotal deaths: 7\n")


def test_friend_wins_while_you_are_down_then_undo(play, tmp_path):
    play(GLEB + [("fight_start", (1, "Beastman")), ("fight_won", None), ("boss_dead", None),
                 ("late_deaths", 1), ("boss_dead", None)])
    assert game_txt(tmp_path).startswith("Beastman: 1\n")
