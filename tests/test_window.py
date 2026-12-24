import tkinter as tk

import pytest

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
