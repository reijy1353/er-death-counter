import tkinter as tk
from datetime import date

import pytest

from er_counter import window
from er_counter.settings import Settings
from er_counter.ui import Overlay
from er_counter.window import should_show


@pytest.mark.parametrize("only, running, front, current, expected", [
    (False, True, "other", False, True),   # setting off: always on top
    (True, False, "other", False, True),   # game not started: "Waiting for Elden Ring..."
    (True, True, "game", False, True),
    (True, False, "game", False, True),    # just started, process check hasn't caught up
    (True, True, "self", False, True),     # F7 search or dragging the box
    (True, True, "other", True, False),    # alt-tabbed
    (True, True, None, True, True),        # nothing in front for a moment: no flicker
    (True, True, None, False, False),
])
def test_should_show(only, running, front, current, expected):
    assert should_show(only, running, front, current) is expected


@pytest.fixture
def overlay():
    root = tk.Tk()
    yield Overlay(root, Settings(opacity=0.5))
    root.destroy()


def shown(ov):
    ov.root.update()
    return ov.root.state() == "normal"


def test_opacity_is_used(overlay):
    overlay.root.update()
    assert overlay.root.attributes("-alpha") == pytest.approx(0.5, abs=0.01)


def test_auto_hide_and_back(overlay):
    overlay.set_auto_visible(False)
    assert not shown(overlay)
    overlay.set_auto_visible(True)
    assert shown(overlay)


def test_f11_wins_over_auto_show(overlay):
    overlay.toggle()
    overlay.set_auto_visible(False)
    overlay.set_auto_visible(True)
    assert not shown(overlay)
    overlay.toggle()
    assert shown(overlay)


def test_f11_in_another_app_is_ignored(overlay):
    overlay.set_auto_visible(False)
    overlay.toggle()
    overlay.set_auto_visible(True)
    assert shown(overlay)


@pytest.mark.parametrize("day, christmas", [
    ((2026, 11, 30), False), ((2026, 12, 1), True), ((2026, 12, 31), True),
    ((2027, 1, 1), True), ((2027, 1, 6), True), ((2027, 1, 7), False), ((2027, 7, 6), False)])
def test_christmas_icon(day, christmas):
    assert window.icon_for(date(*day)) == (window.CHRISTMAS_ICON if christmas else window.ICON_FILE)


@pytest.mark.parametrize("day", [date(2026, 7, 1), date(2026, 12, 24)])
def test_windows_can_read_both_icons(monkeypatch, day):
    used = []

    class Root:
        def iconbitmap(self, path):
            used.append(path)
    window.set_icon(Root(), today=day)
    assert used == [str(window.icon_for(day))]
    root = tk.Tk()
    root.iconbitmap(used[0])  # raises if Windows can't read it
    root.destroy()


def test_icon_has_a_new_name():
    """Windows remembers pictures by file name: icon.ico still shows the 0.7.0 skull on some PCs."""
    assert window.ICON_FILE.name == "derpy.ico"
    assert window.ICON_FILE.exists() and window.CHRISTMAS_ICON.exists()
