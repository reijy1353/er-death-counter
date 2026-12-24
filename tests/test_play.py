import json
import os
import subprocess
from pathlib import Path

import pytest

from er_counter import play
from er_counter.settings import load_settings, save_launcher


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Fake windows and programs. answers = the files picked, in order ("" = cancel)."""
    class World:
        settings = tmp_path / "settings.ini"
        launcher = str(tmp_path / "Start mod.bat")
        answers: list = []
        yes = True
        running = False
        log: list = []
        messages: list = []
    w = World()
    w.answers, w.log, w.messages = [], [], []
    Path(w.launcher).write_text("")

    def say(title, text, **k):
        w.messages.append(text)

    def yes_no(title, text, **k):
        w.log.append("offer")
        return w.yes

    monkeypatch.setattr(play, "SETTINGS_FILE", w.settings)
    monkeypatch.setattr(play.filedialog, "askopenfilename", lambda **k: w.answers.pop(0))
    monkeypatch.setattr(play.messagebox, "showinfo", say)
    monkeypatch.setattr(play.messagebox, "showwarning", say)
    monkeypatch.setattr(play.messagebox, "showerror", say)
    monkeypatch.setattr(play.messagebox, "askyesno", yes_no)
    monkeypatch.setattr(play, "shortcut_path", lambda: tmp_path / "game.lnk")
    monkeypatch.setattr(play, "make_shortcut", lambda: w.log.append("shortcut") or True)
    monkeypatch.setattr(play, "start_counter", lambda: w.log.append("counter"))
    monkeypatch.setattr(play, "start_game", lambda path: w.log.append(path))
    monkeypatch.setattr(play, "game_running", lambda: w.running)
    return w


def test_saved_launcher_just_starts(world):
    save_launcher(world.settings, world.launcher)
    play.main()
    assert world.log == ["counter", world.launcher]
    assert world.messages == []


def test_first_time_asks_saves_and_offers_a_shortcut(world):
    world.answers = [world.launcher.replace("\\", "/")]  # that's how tkinter gives it
    play.main()
    assert world.log == ["offer", "shortcut", "counter", world.launcher]
    assert load_settings(world.settings).launcher == world.launcher


def test_no_shortcut_if_you_say_no(world):
    world.answers, world.yes = [world.launcher], False
    play.main()
    assert world.log == ["offer", "counter", world.launcher]


def test_no_offer_if_the_shortcut_exists(world, tmp_path):
    (tmp_path / "game.lnk").write_text("")
    world.answers = [world.launcher]
    play.main()
    assert world.log == ["counter", world.launcher]


def test_launcher_is_gone(world, tmp_path):
    save_launcher(world.settings, str(tmp_path / "old version" / "x.bat"))
    world.answers = [world.launcher]
    play.main()
    assert world.log == ["counter", world.launcher]
    assert "x.bat" in world.messages[0]
    assert load_settings(world.settings).launcher == world.launcher


def test_cancel_starts_and_saves_nothing(world):
    world.answers = [""]
    play.main()
    assert world.log == []
    assert load_settings(world.settings).launcher == ""


def test_game_already_open(world):
    save_launcher(world.settings, world.launcher)
    world.running = True
    play.main()
    assert world.log == ["counter"]


def test_anticheat_exe_is_refused(world):
    world.answers = ["C:/ER/Game/Start_Protected_Game.exe", world.launcher]
    play.main()
    assert any("EasyAntiCheat" in m and "can't" in m for m in world.messages)
    assert load_settings(world.settings).launcher == world.launcher


@pytest.mark.parametrize("broken", ["save_launcher", "make_shortcut", "start_counter", "start_game"])
def test_errors_are_shown_and_the_rest_goes_on(world, monkeypatch, broken):
    def fail(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(play, broken, fail)
    world.answers = [world.launcher]
    play.main()
    assert "in use" in world.messages[-1]
    assert ("counter" in world.log) == (broken != "start_counter")
    assert (world.launcher in world.log) == (broken != "start_game")


def test_real_shortcut(tmp_path, monkeypatch):
    link = tmp_path / "it's a [test] $x.lnk"
    monkeypatch.setattr(play, "shortcut_path", lambda: link)
    assert play.make_shortcut() is True
    read = "$l = (New-Object -ComObject WScript.Shell).CreateShortcut($env:LINK); " \
           "ConvertTo-Json @($l.TargetPath, $l.WorkingDirectory, $l.IconLocation)"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", read], capture_output=True, text=True,
                         env={**os.environ, "LINK": str(link)}).stdout
    root = Path(play.__file__).resolve().parent.parent
    assert json.loads(out) == [str(root / "play.bat"), str(root), f"{root / 'extras' / 'icon.ico'},0"]
    before = link.read_bytes()
    assert play.make_shortcut() is False  # never replaces one
    assert link.read_bytes() == before


def test_desktop_is_a_real_folder():
    assert play.shortcut_path().parent.is_dir()


def test_game_starts_in_its_own_folder(monkeypatch):
    calls = []
    monkeypatch.setattr(play.os, "startfile", lambda path, **k: calls.append((path, k)))
    play.start_game(r"C:\Mod v1\Start.bat")
    assert calls == [(r"C:\Mod v1\Start.bat", {"cwd": r"C:\Mod v1"})]


def test_no_desktop_is_not_a_crash(world, monkeypatch):
    def fail():
        raise OSError("no desktop")
    monkeypatch.setattr(play, "shortcut_path", fail)
    world.answers = [world.launcher]
    play.main()
    assert "no desktop" in world.messages[-1]
    assert world.log == ["counter", world.launcher]
