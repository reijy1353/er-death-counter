import tkinter as tk
import tkinter.font as tkfont

from er_counter.fonts import TITLE_FONT, load_fonts


def test_bundled_cinzel_is_usable_in_tk():
    assert load_fonts() is True
    root = tk.Tk()
    try:
        assert "Cinzel" in tkfont.families(root)
        assert TITLE_FONT == "Cinzel"
    finally:
        root.destroy()
