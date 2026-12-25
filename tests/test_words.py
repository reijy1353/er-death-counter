"""Elden Rong."""
import tkinter as tk
import tkinter.font

import pytest

from er_counter import app, settings_window, ui
from er_counter.history import run_text, totals_text, write_history
from er_counter.settings import Settings, load_settings, save_settings
from er_counter.settings_window import NAMES, ROWS, SHORTCUTS, SettingsWindow
from er_counter.state import CounterState
from er_counter.themes import quiet_lines
from er_counter.ui import Overlay
from er_counter.words import ELDEN_RONG, translate


@pytest.fixture
def root():
    root = tk.Tk()
    yield root
    root.destroy()


def fought():
    state = CounterState()
    state.set_boss("Margit, the Fell Omen")
    state.add_deaths(3)
    state.boss_dead()
    state.add_deaths(2)
    return state


def test_translate():
    assert translate("Save", "english") == "Save"
    assert translate("Save", "elden_rong") == "Rest at Grace"
    assert translate("no such words", "elden_rong") == "no such words"


def test_the_words_match_what_the_counter_really_says():
    """A changed English text would silently lose its translation."""
    used = {*ROWS, *NAMES.values(), *SHORTCUTS.values(), ui.NO_BOSS,
            app.STATUS_READING, app.STATUS_WAITING} - {"English", "Elden Rong"}
    assert used <= set(ELDEN_RONG)


def test_no_two_options_get_the_same_name():
    assert len(set(ELDEN_RONG.values())) == len(ELDEN_RONG)


def test_history():
    text = run_text(fought().runs[0], "elden_rong")
    assert text == ("Margit, the Fell Omen: 3\n\nDeaths to great enemies: 3\n"
                    "Gravity, the Undefeated: 2\nYOU DIED: 5\n")
    assert "YOU DIED: 5" in totals_text(fought(), "elden_rong")


def test_history_changes_language_both_ways(tmp_path):
    state = fought()
    for language, word in (("english", "Total deaths"), ("elden_rong", "YOU DIED"),
                           ("english", "Total deaths")):
        write_history(tmp_path, "gleb", state, language)
        for name in ("game.txt", "totals.txt"):
            assert f"{word}: 5" in (tmp_path / "gleb" / name).read_text(encoding="utf-8")


def test_overlay(root):
    overlay = Overlay(root, Settings(language="elden_rong"))
    overlay.render(fought(), "")
    assert overlay.boss_label.cget("text") == "No foe ahead"
    assert overlay.count_label.cget("text") == "Foe 0  ·  Shame 5  ·  Total shame 5"
    assert quiet_lines("two_lines", None, 0, 5, "elden_rong") == ("", "Total shame 5")
    overlay.apply(Settings())
    assert overlay.count_label.cget("text") == "Boss 0  ·  Session 5  ·  Total 5"


def test_settings_window_switches_right_away(root, tmp_path):
    path = tmp_path / "settings.ini"
    save_settings(path, Settings())
    window = SettingsWindow(root, path)

    def shown():
        return (root.title(), window.row_widgets["Theme"][0].cget("text"),
                window.value_labels["Theme"].cget("text"), window.buttons["Save"].cget("text"),
                window.desktop_menu.entrycget(2, "label"))

    english = shown()
    assert english == ("ER Death Counter settings", "Theme", "box", "Save", "Only the game")
    window.click("Language", 1)
    assert shown() == ("Roundtable Fold", "Great Rune", "The Golden Border", "Rest at Grace",
                       "Only the suffering")
    assert window.value_labels["Language"].cget("text") == "Elden Rong"
    window.save()
    assert load_settings(path).language == "elden_rong"
    window.click("Language", 1)
    assert shown() == english


@pytest.mark.parametrize("language", ["english", "elden_rong"])
def test_everything_fits_in_the_window(root, tmp_path, language):
    path = tmp_path / "settings.ini"
    save_settings(path, Settings(language=language))
    window = SettingsWindow(root, path)
    root.update()
    for name, *_ in window.row_widgets.values():
        wanted = tk.font.Font(font=name.cget("font")).measure(name.cget("text"))
        assert wanted <= name.winfo_width()
    assert window.preview.root.winfo_reqwidth() <= settings_window.WIDTH
