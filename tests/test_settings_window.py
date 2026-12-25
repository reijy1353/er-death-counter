import ctypes
import tkinter as tk

import pytest

from er_counter import settings_window
from er_counter.settings import Settings, load_settings, save_settings
from er_counter.settings_window import SettingsWindow


@pytest.fixture
def open_window(tmp_path):
    root = tk.Tk()

    def build(**settings):
        path = tmp_path / "settings.ini"
        save_settings(path, Settings(**settings))
        window = SettingsWindow(root, path)
        root.update()
        return window
    yield build
    root.destroy()


def go_to(window, row):
    for _ in range(8):
        if window.row == row:
            return
        window.move(1)
    raise AssertionError(row)


def values(window, row, delta, times):
    go_to(window, row)
    seen = []
    for _ in range(times):
        window.change(delta)
        seen.append(window.value_labels[row].cget("text"))
    return seen


def test_rows_wrap_around(open_window):
    window = open_window(theme="quiet")
    seen = []
    for _ in range(9):
        seen.append(window.row)
        window.move(1)
    assert seen == ["Theme", "Look", "Behaviour", "Strength", "Color", "Corner", "Language",
                    "Game", "Theme"]
    window.move(-2)
    assert window.row == "Game"


def test_values_wrap_around(open_window):
    window = open_window(theme="quiet")
    assert values(window, "Look", 1, 3) == ["number", "one line", "two lines"]
    assert values(window, "Color", -1, 4) == ["blue", "red", "white", "gold"]
    assert window.settings == Settings(theme="quiet")


def test_corner_row(open_window, tmp_path):
    window = open_window()
    assert values(window, "Corner", 1, 4) == ["top left", "bottom right", "bottom left", "top right"]
    window.change(-1)
    window.save()
    assert load_settings(tmp_path / "settings.ini").corner == "bottom_left"


def test_strength_stops_at_its_limits(open_window):
    window = open_window(theme="quiet", quiet_opacity=0.2)
    assert values(window, "Strength", -1, 3) == ["0.15", "0.10", "0.10"]
    assert (window.settings.quiet_opacity, window.settings.opacity) == (0.10, 0.70)


def test_strength_is_the_opacity_on_the_box(open_window):
    window = open_window(opacity=0.9)
    assert values(window, "Strength", 1, 3) == ["0.95", "1.00", "1.00"]
    assert (window.settings.quiet_opacity, window.settings.opacity) == (0.35, 1.0)


@pytest.mark.parametrize("settings, rows", [
    (dict(theme="box"), ["Theme", "Strength", "Color", "Corner", "Language", "Game"]),
    (dict(theme="quiet", quiet_mode="hidden"), ["Theme", "Look", "Behaviour", "Color", "Corner", "Language",
                                                  "Game"]),
])
def test_rows_that_do_nothing_are_skipped(open_window, settings, rows):
    window = open_window(**settings)
    seen = []
    for _ in rows:
        seen.append(window.row)
        window.move(1)
    assert seen == rows
    assert window.row == "Theme"


def test_clicking_a_greyed_out_row_does_nothing(open_window):
    window = open_window()
    window.click("Look", 1)
    assert window.settings == Settings()
    window.click("Color", 1)
    assert window.settings == Settings(color="white")
    assert window.row == "Color"


def test_your_own_color_stays_in_the_list(open_window):
    window = open_window(color="#123456")
    assert values(window, "Color", 1, 5) == ["gold", "white", "red", "blue", "#123456"]


def test_only_save_writes(open_window, tmp_path):
    window = open_window()
    window.change(1)
    assert load_settings(tmp_path / "settings.ini") == Settings()
    window.save()
    assert load_settings(tmp_path / "settings.ini") == Settings(theme="quiet")
    assert "Saved!" in window.status.cget("text")
    window.change(1)
    assert "Saved!" not in window.status.cget("text")


def test_save_error_is_shown(open_window, monkeypatch):
    def locked(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(settings_window, "save_settings", locked)
    window = open_window()
    window.save()
    assert "in use" in window.status.cget("text")


def test_preview_follows_the_settings(open_window):
    window = open_window()
    window.change(1)
    assert window.preview.settings == Settings(theme="quiet")
    before = window.preview.quiet.bottom.cget("text")
    window.fake_death()
    assert window.preview.quiet.bottom.cget("text") != before
    assert float(window.preview.root.attributes("-alpha")) == pytest.approx(0.95, abs=0.01)


def test_hidden_still_shows_something_in_the_preview(open_window):
    window = open_window(theme="quiet", quiet_mode="hidden")
    assert float(window.preview.root.attributes("-alpha")) > 0.9


def test_preview_sits_inside_the_window_and_moves_with_it(open_window):
    window = open_window()
    for place in ("+200+150", "+420+260"):
        window.root.geometry(place)
        window.root.update()
        window.root.update()
        p, b = window.preview.root, window.backdrop
        assert b.winfo_rootx() <= p.winfo_x()
        assert p.winfo_x() + p.winfo_width() <= b.winfo_rootx() + b.winfo_width()
        assert b.winfo_rooty() <= p.winfo_y()
        assert p.winfo_y() + p.winfo_height() <= b.winfo_rooty() + b.winfo_height()


def test_keys(open_window, tmp_path):
    window = open_window()
    window.root.focus_force()
    for key in ("<Right>", "<Down>", "<Left>", "<Return>"):
        window.root.event_generate(key)
        window.root.update()
    assert load_settings(tmp_path / "settings.ini") == Settings(theme="quiet", quiet_look="one_line")


def higher(a, b):
    """Which of the two windows is in front of the other one on screen?"""
    get = ctypes.windll.user32.GetWindow
    get.restype, get.argtypes = ctypes.c_void_p, (ctypes.c_void_p, ctypes.c_uint)
    handles = {int(w.wm_frame(), 16): w for w in (a, b)}
    current = get(int(a.wm_frame(), 16), 0)  # 0 = the window at the very top
    while current not in handles:
        current = get(current, 2)  # 2 = the next one below
    return handles[current]


def test_preview_is_in_front_of_the_window(open_window):
    window = open_window()
    for action in (lambda: None, window.root.lift, lambda: window.change(1),
                   window.root.focus_force, lambda: window.change(1)):
        action()
        window.root.update()
        assert higher(window.root, window.preview.root) is window.preview.root


def test_replacing_a_broken_file_is_mentioned(open_window, tmp_path):
    window = open_window()
    (tmp_path / "settings.ini").write_text("no section here")
    window.save()
    assert "settings.ini.bak" in window.status.cget("text")


def test_window_has_the_icon(open_window):
    window = open_window()
    get_icon = ctypes.windll.user32.SendMessageW
    get_icon.restype, get_icon.argtypes = ctypes.c_void_p, (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    assert get_icon(int(window.root.wm_frame(), 16), 0x7F, 1, 0)  # WM_GETICON, big


def test_missing_icon_is_fine(open_window, tmp_path):
    window = open_window()
    settings_window.set_icon(window.root, tmp_path / "nope.ico")


def pick(monkeypatch, *files):
    """Fake file window; None = cancel."""
    files = list(files)
    monkeypatch.setattr(settings_window, "ask_launcher", lambda parent, current: files.pop(0))


def test_game_row_shows_the_launcher(open_window, monkeypatch):
    window = open_window()
    label = window.value_labels["Game"]
    assert label.cget("text") == "not set"
    pick(monkeypatch, r"C:\Mod\Start.bat", None, r"C:\Mod\2 - Launch ELDEN RING Reforged.BAT")
    window.click("Game", 1)
    assert label.cget("text") == "Start.bat"
    window.click("Game", -1)  # cancelled
    assert label.cget("text") == "Start.bat"
    window.change(1)
    assert label.cget("text") == "2 - Launch ELDEN RING Re…"


def test_only_save_writes_the_launcher(open_window, monkeypatch, tmp_path):
    path = tmp_path / "settings.ini"
    window = open_window()
    pick(monkeypatch, r"C:\Mod\Start.bat")
    window.click("Game", 1)
    assert load_settings(path).launcher == ""
    window.save()
    assert load_settings(path).launcher == r"C:\Mod\Start.bat"
    settings_window.save_launcher(path, r"C:\new.bat")  # play.bat asked again meanwhile
    window.save()
    assert load_settings(path).launcher == r"C:\new.bat"


def test_add_to_desktop_list(open_window, monkeypatch, tmp_path):
    launcher = tmp_path / "Start.bat"
    launcher.write_text("")
    window = open_window()
    window.settings.launcher = str(launcher)
    made = []
    monkeypatch.setattr(settings_window, "make_shortcut", lambda *a: made.append(a) or True)
    labels = [window.desktop_menu.entrycget(i, "label") for i in range(3)]
    assert labels == ["Game + counter", "Only the counter", "Only the game"]
    for i, text in enumerate(labels):
        window.desktop_menu.invoke(i)
        assert text.lower() in window.status.cget("text").lower()
    assert made == [(kind, str(launcher)) for kind in ("both", "counter", "game")]


def test_add_to_desktop_messages(open_window, monkeypatch):
    window = open_window()
    monkeypatch.setattr(settings_window, "make_shortcut", lambda *a: False)
    window.add_to_desktop("both")
    assert "Delete it first" in window.status.cget("text")

    def fail(*a):
        raise OSError("no desktop")
    monkeypatch.setattr(settings_window, "make_shortcut", fail)
    window.add_to_desktop("counter")
    assert "no desktop" in window.status.cget("text")


def test_only_the_game_asks_for_a_missing_launcher(open_window, monkeypatch, tmp_path):
    window = open_window()
    made = []
    monkeypatch.setattr(settings_window, "make_shortcut", lambda *a: made.append(a) or True)
    pick(monkeypatch, None, r"C:\Mod\Start.bat")
    window.add_to_desktop("game")  # cancelled
    assert made == []
    window.add_to_desktop("game")
    assert made == [("game", r"C:\Mod\Start.bat")]
    assert window.value_labels["Game"].cget("text") == "Start.bat"
    assert "Save" in window.status.cget("text")
    assert load_settings(tmp_path / "settings.ini").launcher == ""


def test_preview_sits_in_the_chosen_corner(open_window):
    window = open_window(corner="bottom_left")
    p, b = window.preview.root, window.backdrop
    window.root.update()
    assert p.winfo_x() - b.winfo_rootx() == settings_window.MARGIN
    assert b.winfo_rooty() + b.winfo_height() - p.winfo_y() - p.winfo_height() == settings_window.MARGIN
    window.click("Corner", 1)  # top right
    window.root.update()
    assert p.winfo_y() - b.winfo_rooty() == settings_window.MARGIN
    assert b.winfo_rootx() + b.winfo_width() - p.winfo_x() - p.winfo_width() == settings_window.MARGIN


def test_every_picture_fits_and_comes_by(open_window):
    window = open_window()
    files = set(settings_window.BACKGROUNDS.glob("*.png"))
    seen = set()
    for _ in files:
        assert (window.picture.width(), window.picture.height()) == (settings_window.WIDTH, settings_window.HEIGHT)
        seen.add(window.pictures[-1])
        window.next_picture()
    assert files and seen == files


@pytest.mark.parametrize("broken", [False, True])
def test_no_usable_pictures_is_fine(open_window, monkeypatch, tmp_path, broken):
    if broken:
        (tmp_path / "broken.png").write_text("not a picture")
    monkeypatch.setattr(settings_window, "BACKGROUNDS", tmp_path)
    window = open_window()
    window.next_picture()
    assert not window.backdrop.find_withtag("picture")
