import json
import os
import subprocess
from datetime import date
from pathlib import Path

import pytest

from er_counter import play
from er_counter.settings import load_settings, save_launcher
from er_counter.window import CHRISTMAS_ICON, ICON_FILE, icon_for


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
    monkeypatch.setattr(play, "shortcut_path", lambda *a: tmp_path / "game.lnk")
    monkeypatch.setattr(play, "make_shortcut", lambda *a: w.log.append("shortcut") or True)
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


@pytest.mark.parametrize("folder", ["it's a [test] $x", "Șerban 日本"])
def test_real_shortcut(tmp_path, monkeypatch, folder):
    root = tmp_path / folder
    root.mkdir()
    (root / "play.bat").write_text("")
    (root / "icon.ico").write_text("")
    link = root / "game.lnk"
    monkeypatch.setattr(play, "ROOT", root)
    monkeypatch.setattr(play, "icon_for", lambda day: root / "icon.ico")
    monkeypatch.setattr(play, "shortcut_path", lambda *a: link)
    assert play.make_shortcut() is True
    read = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $i = ''; " \
           "$l = (New-Object -ComObject Shell.Application).Namespace($env:FOLDER).ParseName('game.lnk').GetLink; " \
           "$n = $l.GetIconLocation([ref]$i); ConvertTo-Json @($l.Path, $l.WorkingDirectory, $i, $n)"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", read], capture_output=True,
                         env={**os.environ, "FOLDER": str(root)}).stdout.decode("utf-8-sig")
    assert json.loads(out) == [str(root / "play.bat"), str(root), str(root / "icon.ico"), 0]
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
    def fail(*a):
        raise OSError("no desktop")
    monkeypatch.setattr(play, "shortcut_path", fail)
    world.answers = [world.launcher]
    play.main()
    assert "no desktop" in world.messages[-1]
    assert world.log == ["counter", world.launcher]


def test_failed_shortcut_leaves_nothing_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(play, "shortcut_path", lambda *a: tmp_path / "game.lnk")
    monkeypatch.setattr(play, "SHORTCUT_SCRIPT", "[IO.File]::WriteAllBytes($env:ER_LINK, @()); exit 1")
    with pytest.raises(OSError):
        play.make_shortcut()
    assert list(tmp_path.iterdir()) == []


def test_shortcuts_are_not_suggested(world):
    """Windows would give us the shortcut's target without its options."""
    assert ".lnk" not in str(play.FILE_TYPES)
    world.answers = [world.launcher]
    play.main()
    assert "not a shortcut" in world.messages[0]


def test_replaced_broken_settings_are_mentioned(world):
    world.settings.write_text("no section here")
    world.answers = [world.launcher]
    play.main()
    assert "settings.ini.bak" in world.messages[-1]
    assert world.log[-1] == world.launcher


@pytest.mark.parametrize("kind, launcher, target, icon", [
    ("both", "", play.ROOT / "play.bat", str(icon_for(date.today()))),
    ("counter", "", play.ROOT / "run.bat", str(icon_for(date.today()))),
    ("game", r"C:\Mod\Game.EXE", r"C:\Mod\Game.EXE", r"C:\Mod\Game.EXE"),
    ("game", r"C:\Mod\Start.bat", r"C:\Mod\Start.bat", ""),  # a bat has no icon of its own
])
def test_what_each_shortcut_starts(tmp_path, monkeypatch, kind, launcher, target, icon):
    link = tmp_path / "x.lnk"
    seen = {}

    def run(command, env, **k):
        seen.update(env)
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(play, "shortcut_path", lambda k: link if k == kind else None)
    monkeypatch.setattr(play.subprocess, "run", run)
    assert play.make_shortcut(kind, launcher) is True
    assert (seen["ER_LINK"], seen["ER_TARGET"], seen["ER_ICON"]) == (str(link), str(target), icon)
    assert seen["ER_FOLDER"] == str(Path(target).parent)


def test_shortcut_names_are_different():
    assert len({play.shortcut_path(kind) for kind in play.SHORTCUT_NAMES}) == 3
    assert play.shortcut_path().name == "ELDEN RING + Death Counter.lnk"  # the name since 0.7.0


def test_real_shortcut_without_an_icon(tmp_path, monkeypatch):
    launcher = tmp_path / "Start.bat"
    launcher.write_text("")
    link = tmp_path / "x.lnk"
    monkeypatch.setattr(play, "shortcut_path", lambda kind: link)
    assert play.make_shortcut("game", str(launcher)) is True
    assert link.stat().st_size > 0


SUMMER, CHRISTMAS = date(2027, 7, 1), date(2026, 12, 24)


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(play, "shortcut_path", lambda kind="both": tmp_path / play.SHORTCUT_NAMES[kind])
    return tmp_path


def has(link, icon):
    return str(icon).encode("utf-16-le") in link.read_bytes()


def test_shortcuts_change_with_the_season(desktop, monkeypatch):
    monkeypatch.setattr(play, "icon_for", lambda day: ICON_FILE)
    play.make_shortcut("both")
    play.make_shortcut("counter")
    monkeypatch.setattr(play, "icon_for", icon_for)
    links = [desktop / play.SHORTCUT_NAMES[kind] for kind in ("both", "counter")]
    for day, new, old in ((CHRISTMAS, CHRISTMAS_ICON, ICON_FILE), (SUMMER, ICON_FILE, CHRISTMAS_ICON)):
        done = play.update_shortcuts(day)
        assert done.wait(30) == 0
        assert all(has(link, new) and not has(link, old) for link in links)
        assert play.update_shortcuts(day) is None  # nothing left to do, so no PowerShell at every start


def test_shortcuts_with_another_icon_are_left_alone(desktop):
    link = desktop / play.SHORTCUT_NAMES["both"]
    link.write_bytes(r"C:\my own.ico".encode("utf-16-le"))
    assert play.update_shortcuts(CHRISTMAS) is None


def test_the_first_icon_is_replaced_too(desktop, monkeypatch):
    old = ICON_FILE.with_name("icon.ico")  # 0.7.0 and 0.7.1
    monkeypatch.setattr(play, "icon_for", lambda day: old)
    play.make_shortcut("both")
    monkeypatch.setattr(play, "icon_for", icon_for)
    assert play.update_shortcuts(SUMMER).wait(30) == 0
    assert has(desktop / play.SHORTCUT_NAMES["both"], ICON_FILE)


def test_update_never_raises(monkeypatch):
    def fail(*a):
        raise OSError("no desktop")
    monkeypatch.setattr(play, "shortcut_path", fail)
    assert play.update_shortcuts(CHRISTMAS) is None
