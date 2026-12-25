"""Which corner of the screen the counter sits in."""
import tkinter as tk
from dataclasses import replace
from types import SimpleNamespace

import pytest

from er_counter.settings import CORNERS, Settings, load_settings
from er_counter.state import CounterState
from er_counter.ui import Overlay


@pytest.fixture
def make():
    root = tk.Tk()

    def build(**settings):
        overlay = Overlay(root, Settings(**settings))
        root.update()
        return overlay
    yield build
    root.destroy()


def gaps(overlay):
    """Empty pixels between the counter and each edge of the screen."""
    w = overlay.root
    w.update()
    return {"left": w.winfo_x(), "right": w.winfo_screenwidth() - w.winfo_x() - w.winfo_width(),
            "top": w.winfo_y(), "bottom": w.winfo_screenheight() - w.winfo_y() - w.winfo_height()}


def drag(overlay, x, y):
    w = overlay.root
    overlay._drag_start(SimpleNamespace(x_root=w.winfo_x(), y_root=w.winfo_y()))
    overlay._drag_move(SimpleNamespace(x_root=x, y_root=y))
    w.update()


@pytest.mark.parametrize("theme", ["box", "quiet"])
@pytest.mark.parametrize("corner", CORNERS)
def test_stays_in_its_corner_when_the_text_grows(make, corner, theme):
    overlay = make(corner=corner, theme=theme)
    state = CounterState()
    for boss in ("Patches", "Beast Clergyman and somebody with a really long name"):
        state.set_boss(boss)
        overlay.render(state, "")
        found = gaps(overlay)
        assert [found[side] for side in corner.split("_")] == [20, 20]


def test_quiet_text_leans_to_its_side(make):
    overlay = make(theme="quiet", corner="bottom_left")
    assert overlay.quiet.bottom.cget("anchor") == "w"
    overlay.apply(replace(overlay.settings, corner="top_right"))
    assert overlay.quiet.bottom.cget("anchor") == "e"


def test_new_corner_wins_over_dragging_but_other_settings_dont(make):
    overlay = make()
    drag(overlay, 300, 250)
    overlay.apply(replace(overlay.settings, color="red"))
    assert (gaps(overlay)["left"], gaps(overlay)["top"]) == (300, 250)
    overlay.apply(replace(overlay.settings, corner="bottom_left"))
    assert (gaps(overlay)["left"], gaps(overlay)["bottom"]) == (20, 20)


@pytest.mark.parametrize("corner", CORNERS)
def test_search_fits_on_the_screen_without_covering_the_counter(make, corner):
    overlay = make(corner=corner)
    x, y = overlay._popup_xy(340)
    w = overlay.root
    assert 0 <= x and x + 380 <= w.winfo_screenwidth()
    assert 0 <= y and y + 340 <= w.winfo_screenheight()
    assert y >= w.winfo_y() + w.winfo_height() or y + 340 <= w.winfo_y()


@pytest.mark.parametrize("text, corner", [
    ("bottom_left", "bottom_left"), ("Top_Left", "top_left"), ("middle", "top_right")])
def test_corner_in_the_file(tmp_path, text, corner):
    path = tmp_path / "settings.ini"
    path.write_text(f"[overlay]\ncorner = {text}\n")
    assert load_settings(path).corner == corner
