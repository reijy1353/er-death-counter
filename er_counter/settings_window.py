"""The window settings.bat opens: scroll through the looks, see them live, save.
Run with: python -m er_counter.settings_window"""
from __future__ import annotations

import ctypes
import random
import tkinter as tk
from pathlib import Path

from .fonts import ui_font
from .play import ask_launcher, make_shortcut, update_shortcuts
from .settings import (COLORS, CORNERS, LANGUAGES, LOOKS, MAX_OPACITY, MIN_OPACITY, MIN_QUIET_OPACITY, MODES, THEMES,
                       color_code, load_settings, save_launcher, save_settings)
from .state import CounterState
from .themes import BG, DIM, TEXT
from .ui import FG, SELECT, Overlay
from .window import set_icon
from .words import translate

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "settings.ini"
BACKGROUNDS = SETTINGS_FILE.with_name("extras") / "backgrounds"  # any 480x270 .png in here is used
ROWS = ("Theme", "Look", "Behaviour", "Strength", "Color", "Corner", "Language", "Game")
NAMES = {"one_line": "one line", "two_lines": "two lines", "faint": "always faint",
         "glow": "faint + glow", "hidden": "hidden until you die",
         "english": "English", "elden_rong": "Elden Rong",
         **{corner: corner.replace("_", " ") for corner in CORNERS}}
STEP = 0.05
SHORTCUTS = {"both": "Game + counter", "counter": "Only the counter", "game": "Only the game"}
LONGEST_NAME = 24  # letters of the launcher's name that fit
WIDTH, HEIGHT = 480, 270  # the preview's backdrop
MARGIN = 10  # between the preview and the edge of the backdrop



def keep_in_front(window: tk.Toplevel, owner: tk.Tk) -> None:
    """window stays right in front of owner and minimizes with it. tkinter has transient() for
    this, but it does nothing for windows without a title bar."""
    set_long = ctypes.windll.user32.SetWindowLongPtrW
    set_long.restype, set_long.argtypes = ctypes.c_void_p, (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
    set_long(int(window.wm_frame(), 16), -8, int(owner.wm_frame(), 16))  # -8 = GWLP_HWNDPARENT
    window.lift()


class SettingsWindow:
    def __init__(self, root: tk.Tk, path: Path) -> None:
        self.root, self.path = root, path
        self.settings = load_settings(path)
        self.saved_launcher = self.settings.launcher
        self.row = "Theme"
        self.colors = list(COLORS)
        if self.settings.color not in self.colors:
            self.colors.append(self.settings.color)  # your own code from the file
        font = ui_font()
        set_icon(root)
        root.configure(bg=BG)
        root.resizable(False, False)

        self.backdrop = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0)
        self.backdrop.pack(padx=16, pady=(16, 10))
        for i, color in enumerate(("#1c2016", "#5d6b3a", "#c9c6a8")):  # cave, grass, sky
            self.backdrop.create_rectangle(i * WIDTH / 3, 0, (i + 1) * WIDTH / 3, HEIGHT,
                                           fill=color, outline="")
        self.pictures = sorted(BACKGROUNDS.glob("*.png"))
        random.shuffle(self.pictures)
        self.next_picture()
        self.backdrop.bind("<Button-1>", lambda e: self.next_picture())

        self.row_widgets: dict[str, list[tk.Label]] = {}
        self.value_labels: dict[str, tk.Label] = {}
        table = tk.Frame(root, bg=BG)
        table.pack(fill="x", padx=16)
        table.columnconfigure(2, weight=1)
        for y, row in enumerate(ROWS):
            name = tk.Label(table, text=row, anchor="w", width=12, font=(font, 12))
            left = tk.Label(table, text="◄", font=("Segoe UI", 11), padx=8, cursor="hand2")
            value = tk.Label(table, font=(font, 12))
            right = tk.Label(table, text="►", font=("Segoe UI", 11), padx=8, cursor="hand2")
            for x, widget in enumerate((name, left, value, right)):
                widget.grid(row=y, column=x, sticky="nsew", ipady=3)
            for widget, delta in ((name, 0), (left, -1), (value, 0), (right, 1)):
                widget.bind("<Button-1>", lambda e, r=row, d=delta: self.click(r, d))
            self.row_widgets[row] = [name, left, value, right]
            self.value_labels[row] = value

        buttons = tk.Frame(root, bg=BG)
        buttons.pack(pady=(12, 4))
        self.buttons: dict[str, tk.Button] = {}
        for text, command in (("Fake death", self.fake_death), ("Save", self.save),
                              ("Add to desktop", self.show_desktop_menu)):
            button = tk.Button(buttons, text=text, command=command, font=(font, 11), bg=SELECT,
                               fg=TEXT, activebackground=FG, activeforeground=BG, relief="flat",
                               padx=16, takefocus=False)
            button.pack(side="left", padx=8)
            self.buttons[text] = button
        self.desktop_menu = tk.Menu(root, tearoff=False, font=(font, 11), bg=SELECT, fg=TEXT,
                                    activebackground=FG, activeforeground=BG)
        for kind, text in SHORTCUTS.items():
            self.desktop_menu.add_command(label=text, command=lambda k=kind: self.add_to_desktop(k))
        self.status = tk.Label(root, bg=BG, fg=DIM, font=(font, 9), wraplength=WIDTH)
        self.status.pack(pady=(0, 12))

        self.state = CounterState()
        self.state.set_boss("Tree Sentinel")
        self.state.add_deaths(40)
        window = tk.Toplevel(root)
        self.preview = Overlay(window, self.settings, preview=True)
        window.attributes("-topmost", False)  # above this window, not above everything
        window.bind("<Button-1>", lambda e: root.focus_force())

        for key, action in (("<Up>", lambda: self.move(-1)), ("<Down>", lambda: self.move(1)),
                            ("<Left>", lambda: self.change(-1)), ("<Right>", lambda: self.change(1)),
                            ("<Return>", self.save), ("<Escape>", root.destroy)):
            root.bind(key, lambda e, a=action: a())
        root.bind("<Configure>", lambda e: self._place_preview())
        self._help()
        self._show()
        self.preview.render(self.state, "preview")
        root.update_idletasks()
        self._own_preview()
        if self.settings.quiet_mode == "hidden":
            self.preview.glow()

    def next_picture(self) -> None:
        """Another screenshot behind the preview. Without pictures the plain colors stay."""
        while self.pictures:
            path = self.pictures.pop(0)
            try:
                self.picture = tk.PhotoImage(master=self.root, file=str(path))
            except tk.TclError:
                continue  # can't be opened: don't try it again
            self.pictures.append(path)
            self.backdrop.delete("picture")
            self.backdrop.create_image(0, 0, image=self.picture, anchor="nw", tags="picture")
            return

    # --- what the rows do --------------------------------------------------
    def _enabled(self, row: str) -> bool:
        """Rows that would change nothing on this theme are greyed out."""
        quiet = self.settings.theme == "quiet"
        if row in ("Look", "Behaviour"):
            return quiet
        return not (row == "Strength" and quiet and self.settings.quiet_mode == "hidden")

    def _option(self, row: str) -> tuple[str, tuple[str, ...]]:
        """(name in Settings, everything you can pick)"""
        return {"Theme": ("theme", THEMES), "Look": ("quiet_look", LOOKS),
                "Behaviour": ("quiet_mode", MODES), "Color": ("color", tuple(self.colors)),
                "Corner": ("corner", CORNERS),
                "Language": ("language", LANGUAGES)}[row]

    def _strength(self) -> tuple[str, float]:
        """(name in Settings, lowest value)"""
        if self.settings.theme == "quiet":
            return "quiet_opacity", MIN_QUIET_OPACITY
        return "opacity", MIN_OPACITY

    def move(self, delta: int) -> None:
        step = 1 if delta > 0 else -1
        for _ in range(abs(delta)):
            i = ROWS.index(self.row) + step
            while not self._enabled(ROWS[i % len(ROWS)]):
                i += step
            self.row = ROWS[i % len(ROWS)]
        self._show()

    def change(self, delta: int) -> None:
        if self.row == "Game":
            self._pick_launcher()
            return
        if self.row == "Strength":
            name, low = self._strength()
            value = round(getattr(self.settings, name) + delta * STEP, 2)
            setattr(self.settings, name, max(low, min(MAX_OPACITY, value)))
        else:
            name, options = self._option(self.row)
            i = options.index(getattr(self.settings, name)) + delta
            setattr(self.settings, name, options[i % len(options)])
        self._help()
        self._show()
        self.preview.apply(self.settings)
        self._own_preview()
        if self.row == "Behaviour" or self.settings.quiet_mode == "hidden":
            self.preview.glow()  # show what it does; hidden would be an empty preview
        self._place_preview()

    def click(self, row: str, delta: int) -> None:
        if not self._enabled(row):
            return
        self.row = row
        if delta:
            self.change(delta)
        else:
            self._show()

    def fake_death(self) -> None:
        self.state.add_deaths(1)
        self.preview.render(self.state, "preview")
        self.preview.glow()
        self._place_preview()

    def save(self) -> None:
        try:
            replaced = save_settings(self.path, self.settings)
            if self.settings.launcher != self.saved_launcher:
                replaced = save_launcher(self.path, self.settings.launcher) or replaced
                self.saved_launcher = self.settings.launcher
        except OSError as e:
            self.status.config(text=f"Couldn't save: {e}", fg=color_code("red"))
        else:
            text = self._say("Saved! The counter changes by itself.")
            if replaced:
                text = "Saved! Your old file was broken, a copy is in settings.ini.bak."
            self.status.config(text=text, fg=FG)

    def show_desktop_menu(self) -> None:
        self.desktop_menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def _pick_launcher(self) -> bool:
        launcher = ask_launcher(self.root, self.settings.launcher)
        if launcher:
            self.settings.launcher = launcher
            self._help()
            self._show()
        return bool(launcher)

    def add_to_desktop(self, kind: str) -> None:
        picked = False
        if kind == "game" and not Path(self.settings.launcher).is_file():
            picked = self._pick_launcher()
            if not picked:
                return
        try:
            made = make_shortcut(kind, self.settings.launcher)
        except OSError as e:
            self.status.config(text=f"Couldn't make the shortcut: {e}", fg=color_code("red"))
            return
        text = (f"Done! On your desktop: {self._say(SHORTCUTS[kind]).lower()}." if made
                else "It's already on your desktop. Delete it first if it doesn't work.")
        if picked:
            text += " Save to remember the launcher."
        self.status.config(text=text, fg=FG)

    def _launcher_name(self) -> str:
        name = Path(self.settings.launcher).name
        if len(name) > LONGEST_NAME:
            name = name[:LONGEST_NAME] + "…"
        return name or self._say("not set")

    # --- display -----------------------------------------------------------
    def _say(self, text: str) -> str:
        return translate(text, self.settings.language)

    def _help(self) -> None:
        self.status.config(text=self._say("Arrows = choose  ·  Enter = save  ·  Esc = close  ·  Click the picture = next one"), fg=DIM)

    def _show(self) -> None:
        self.root.title(self._say("ER Death Counter settings"))
        for text, button in self.buttons.items():
            button.config(text=self._say(text))
        for i, text in enumerate(SHORTCUTS.values()):
            self.desktop_menu.entryconfig(i, label=self._say(text))
        for row in ROWS:
            if row == "Strength":
                text = f"{getattr(self.settings, self._strength()[0]):.2f}"
            elif row == "Game":
                text = self._launcher_name()
            else:
                value = getattr(self.settings, self._option(row)[0])
                text = self._say(NAMES.get(value, value))
            self.value_labels[row].config(text=text)
            self.row_widgets[row][0].config(text=self._say(row))
            color = (FG if row == self.row else TEXT) if self._enabled(row) else SELECT
            for widget in self.row_widgets[row]:
                widget.config(fg=color, bg="#1f1b12" if row == self.row else BG)

    def _place_preview(self) -> None:
        """In its corner of the backdrop, like on the real screen."""
        window = self.preview.root
        window.update_idletasks()
        x, y = self.backdrop.winfo_rootx() + MARGIN, self.backdrop.winfo_rooty() + MARGIN
        if self.settings.corner.endswith("right"):
            x += WIDTH - window.winfo_reqwidth() - 2 * MARGIN
        if self.settings.corner.startswith("bottom"):
            y += HEIGHT - window.winfo_reqheight() - 2 * MARGIN
        window.geometry(f"+{x}+{y}")

    def _own_preview(self) -> None:
        keep_in_front(self.preview.root, self.root)


def main() -> None:
    # without its own id the taskbar shows Python's icon
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("er-death-counter.settings")
    update_shortcuts()
    root = tk.Tk()
    SettingsWindow(root, SETTINGS_FILE)
    root.focus_force()
    root.mainloop()


if __name__ == "__main__":
    main()
