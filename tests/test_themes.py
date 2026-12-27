import tkinter as tk

import pytest

from er_counter import ui
from er_counter.settings import Settings
from er_counter.state import CounterState
from er_counter.themes import quiet_lines
from er_counter.ui import Overlay


@pytest.mark.parametrize("look, boss, expected", [
    ("two_lines", "Tree Sentinel", ("Tree Sentinel", "40  ·  Total 112")),
    ("one_line", "Tree Sentinel", ("", "Tree Sentinel  ·  40")),
    ("number", "Tree Sentinel", ("", "40")),
    ("two_lines", None, ("", "Total 112")),
    ("one_line", None, ("", "Total 112")),
    ("number", None, ("", "112")),
])
def test_quiet_lines(look, boss, expected):
    assert quiet_lines(look, boss, 40 if boss else 0, 112) == expected


@pytest.fixture
def root():
    root = tk.Tk()
    yield root
    root.destroy()


@pytest.fixture
def make(root, monkeypatch):
    monkeypatch.setattr(ui, "GLOW_MS", 120)
    monkeypatch.setattr(ui, "MESSAGE_MS", 200)
    monkeypatch.setattr(ui, "FADE_STEP", 0.3)
    monkeypatch.setattr(ui, "FADE_MS", 5)

    def build(**settings):
        overlay = Overlay(root, Settings(**settings))
        state = CounterState()
        state.set_boss("Margit")
        state.add_deaths(3)
        overlay.render(state, "status")
        root.update()
        return overlay
    return build


def wait(root, ms):
    done = tk.BooleanVar(root)
    root.after(ms, lambda: done.set(True))
    root.wait_variable(done)


def alpha(overlay):
    return pytest.approx(float(overlay.root.attributes("-alpha")), abs=0.01)


def texts(widget):
    """Every text you can see in the window."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label) and child.winfo_ismapped() and child.cget("text"):
            found.append(child.cget("text"))
        found += texts(child)
    return found


def test_themes_can_be_switched(make, root):
    ov = make()
    box = ["Margit", "Boss 3  ·  Session 3  ·  Total 3", "status"]
    assert texts(root) == box
    ov.apply(Settings(theme="quiet"))
    root.update()
    assert texts(root) == ["Margit", "3  ·  Total 3"]
    assert 0.35 == alpha(ov)
    assert str(root.attributes("-transparentcolor")) == ui.BG
    ov.apply(Settings())
    root.update()
    assert texts(root) == box
    assert 0.70 == alpha(ov)
    assert str(root.attributes("-transparentcolor")) == ""


def test_text_stays_in_the_right_corner(make, root):
    ov = make(theme="quiet")
    for look in ("number", "one_line", "two_lines"):
        ov.apply(Settings(theme="quiet", quiet_look=look))
        root.update()
        assert root.winfo_screenwidth() - root.winfo_x() - root.winfo_width() == 20


def test_color(make, root):
    ov = make(color="blue")
    assert ov.boss_label.cget("fg") == "#9fc3dc"
    ov.apply(Settings(color="#123456"))
    assert ov.boss_label.cget("fg") == "#123456"


@pytest.mark.parametrize("look", ["number", "one_line", "two_lines"])
def test_every_quiet_look_uses_the_color(make, root, look):
    make(theme="quiet", quiet_look=look, color="#123456")
    assert "#123456" in [w.cget("fg") for f in root.winfo_children() if f.winfo_ismapped()
                         for w in f.winfo_children() if w.winfo_ismapped()]


@pytest.mark.parametrize("settings, during, after", [
    (dict(theme="quiet", quiet_mode="glow"), 0.95, 0.35),
    (dict(theme="quiet", quiet_mode="hidden"), 0.95, 0.0),
    (dict(theme="quiet", quiet_mode="faint"), 0.35, 0.35),
    (dict(theme="box"), 0.70, 0.70),
])
def test_glow(make, root, settings, during, after):
    ov = make(**settings)
    ov.glow()
    assert during == alpha(ov)
    wait(root, 250)
    assert after == alpha(ov)


def test_second_glow_starts_over(make, root):
    ov = make(theme="quiet")
    ov.glow()
    wait(root, 80)
    ov.glow()
    wait(root, 80)  # the first glow would be over by now
    assert 0.95 == alpha(ov)


def test_theme_change_ends_the_glow(make, root):
    ov = make(theme="quiet")
    ov.glow()
    ov.apply(Settings())
    wait(root, 250)
    assert 0.70 == alpha(ov)


@pytest.mark.parametrize("hide, show", [
    (lambda ov: ov.toggle(), lambda ov: ov.toggle()),
    (lambda ov: ov.set_auto_visible(False), lambda ov: ov.set_auto_visible(True)),
])
def test_theme_change_while_hidden_stays_hidden(make, root, hide, show):
    ov = make()
    hide(ov)
    ov.apply(Settings(theme="quiet"))
    ov.glow()
    root.update()
    assert root.state() == "withdrawn"
    show(ov)
    root.update()
    assert root.state() == "normal"


@pytest.mark.parametrize("mode", ["faint", "glow", "hidden"])
def test_message_shows_for_a_moment(make, root, mode):
    ov = make(theme="quiet", quiet_mode=mode)
    state = CounterState()
    ov.render(state, "s", "Saved!")
    root.update()
    assert "Saved!" in texts(root)
    assert 0.95 == alpha(ov)
    ov.glow()  # a shorter glow doesn't cut the message off
    wait(root, 150)
    ov.render(state, "s", "Saved!")  # the same message doesn't start over
    wait(root, 150)
    assert "Saved!" not in texts(root)
    ov.render(state, "s", None)
    ov.render(state, "s", "Saved!")
    root.update()
    assert "Saved!" in texts(root)
    ov.render(state, "s", None)  # undone: no reason to keep showing it
    root.update()
    assert "Saved!" not in texts(root)


def test_box_has_no_extra_message(make, root):
    ov = make()
    ov.say("NG+1")
    root.update()
    assert "NG+1" not in texts(root)
    assert 0.70 == alpha(ov)


def test_preview_leaves_the_position_alone(root):
    window = tk.Toplevel(root)
    window.geometry("+300+300")
    ov = Overlay(window, Settings(theme="quiet"), preview=True)
    ov.render(CounterState(), "s")
    root.update()
    assert (window.winfo_x(), window.winfo_y()) == (300, 300)
    assert not window.bind("<Button-3>")


def drag_to(root, widget, x, y):
    """Drag the window so its left top corner lands on x, y."""
    widget.event_generate("<ButtonPress-1>", rootx=root.winfo_x() + 5, rooty=root.winfo_y() + 5)
    widget.event_generate("<B1-Motion>", rootx=x + 5, rooty=y + 5)
    root.update()


LONG = "Commander Niall and his very long name"


@pytest.mark.parametrize("look", ["number", "one_line", "two_lines"])
def test_dragged_text_keeps_its_outer_edge(make, root, look):
    ov = make(theme="quiet", quiet_look=look)
    long_name = CounterState()
    long_name.set_boss(LONG)
    screen = root.winfo_screenwidth()

    def edges():
        root.update()
        return root.winfo_x(), root.winfo_x() + root.winfo_width(), root.winfo_y()

    drag_to(root, ov.quiet.bottom, screen - root.winfo_width() - 30, 200)
    assert edges()[1:] == (screen - 30, 200)
    ov.render(long_name, "s", "Saved! F8 again = undo")
    assert edges()[1:] == (screen - 30, 200)

    ov.render(CounterState(), "s", None)
    drag_to(root, ov.quiet.bottom, 30, 300)
    ov.render(long_name, "s", "Saved! F8 again = undo")
    assert edges()[::2] == (30, 300)
    assert ov.quiet.bottom.cget("anchor") == "w"


def test_dragged_text_stays_on_screen_as_a_box(make, root):
    ov = make(theme="quiet", quiet_look="number")
    screen = root.winfo_screenwidth()
    drag_to(root, ov.quiet.bottom, screen - root.winfo_width() - 30, 200)
    ov.apply(Settings())
    root.update()
    assert root.winfo_x() + root.winfo_width() == screen - 30


def test_message_survives_switching_from_box_to_quiet(make, root):
    overlay = make(theme="box")
    state = CounterState()
    overlay.render(state, "status", "Backup failed")
    overlay.apply(Settings(theme="quiet"))
    root.update()
    assert "Backup failed" in texts(overlay.quiet)
    wait(root, 300)
    overlay.apply(Settings(theme="quiet", color="red"))  # already shown: not again
    assert "Backup failed" not in texts(overlay.quiet)


def test_overlay_shows_the_short_name(make):
    state = CounterState()
    state.start_fight("Knight, Warrior", "Knight & others")
    for theme in ("box", "quiet"):
        overlay = make(theme=theme)
        overlay.render(state, "status")
        label = overlay.boss_label if theme == "box" else overlay.quiet.top
        assert label.cget("text") == "Knight & others"
