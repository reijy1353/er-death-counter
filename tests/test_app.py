"""Runs the whole app with a fake game and fake hotkeys, in a temp folder."""
import json

import pytest

from er_counter import app
from er_counter.ui import Overlay


@pytest.fixture
def play(tmp_path, monkeypatch):
    """play(steps): each step is an event tuple, or a function called with the overlay."""
    monkeypatch.setattr(app, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(app, "SETTINGS_FILE", tmp_path / "settings.ini")
    monkeypatch.setattr(app, "HISTORY_DIR", tmp_path / "history")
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
            ov.root.after(130, lambda: step(rest))  # the app handles events every 100 ms

        monkeypatch.setattr(app, "Overlay", TestOverlay)
        monkeypatch.setattr(app, "poll_game", lambda events, stop: box.update(events=events))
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
